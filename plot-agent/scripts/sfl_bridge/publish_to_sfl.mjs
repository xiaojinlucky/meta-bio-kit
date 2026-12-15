#!/usr/bin/env node
// Publish prepared candidate records (from collect_bizard.py or prepare_local_cases.py)
// into a local Scientific Figure Library (SFL) MCP server via stdio JSON-RPC.
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { chmod, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import os from 'node:os';
import path from 'node:path';

function printHelp() {
  console.log(`Usage:
  node publish_to_sfl.mjs --candidates <candidates.json> [--sfl-entry <dist/index.js>] [options]

Options:
  --candidates PATH        Path to candidates JSON array (required)
  --sfl-entry PATH         Path to SFL MCP dist/index.js (or set env SFL_MCP_ENTRY)
  --out-dir PATH           Output directory for logs and summary (default: ./sfl-publish-out)
  --mode preflight|publish preflight uses an isolated temp SFL library; publish writes to your active library (default: preflight)
  --preflight-limit N      Max candidates tested in preflight mode (default: 3)
  --operation-prefix STR   Idempotency operationId prefix (default: plotagent-import)
  --help                   Show this help message and exit
`);
}

function parseArgs(argv) {
  const opts = {
    candidates: null,
    sflEntry: process.env.SFL_MCP_ENTRY || null,
    outDir: path.resolve('./sfl-publish-out'),
    mode: 'preflight',
    preflightLimit: 3,
    operationPrefix: 'plotagent-import',
    help: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--help' || arg === '-h') {
      opts.help = true;
    } else if (arg === '--candidates') {
      opts.candidates = argv[++i];
    } else if (arg === '--sfl-entry') {
      opts.sflEntry = argv[++i];
    } else if (arg === '--out-dir') {
      opts.outDir = path.resolve(argv[++i]);
    } else if (arg === '--mode') {
      opts.mode = argv[++i];
    } else if (arg === '--preflight-limit') {
      opts.preflightLimit = Number.parseInt(argv[++i], 10);
    } else if (arg === '--operation-prefix') {
      opts.operationPrefix = argv[++i];
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }
  return opts;
}

const opts = parseArgs(process.argv.slice(2));
if (opts.help) {
  printHelp();
  process.exit(0);
}

if (!opts.candidates) {
  console.error('Error: --candidates is required. Run with --help for usage.');
  process.exit(2);
}
if (!opts.sflEntry) {
  console.error('Error: --sfl-entry (or SFL_MCP_ENTRY env var) pointing to SFL dist/index.js is required.');
  process.exit(2);
}
if (!['preflight', 'publish'].includes(opts.mode)) {
  console.error(`Error: invalid --mode "${opts.mode}", expected preflight or publish.`);
  process.exit(2);
}

await mkdir(opts.outDir, { recursive: true });
const env = { ...process.env };
delete env.FIGURE_WORKSPACE_DIR;

let tempStateDir = null;
if (opts.mode === 'preflight') {
  tempStateDir = await mkdtemp(path.join(os.tmpdir(), 'plotagent-sfl-preflight-'));
  Object.assign(env, {
    FIGURE_LIBRARY_DIR: path.join(tempStateDir, 'library'),
    XDG_CONFIG_HOME: path.join(tempStateDir, 'config'),
    XDG_DATA_HOME: path.join(tempStateDir, 'data'),
    SFL_WORKSPACE_LOCATOR_PATH: path.join(tempStateDir, 'config', 'workspace-locator.json'),
    APPDATA: path.join(tempStateDir, 'config'),
    LOCALAPPDATA: path.join(tempStateDir, 'data'),
    SFL_DIAGNOSTICS_DIR: path.join(tempStateDir, 'diagnostics'),
  });
}

const serverEntry = path.resolve(opts.sflEntry);
const child = spawn(process.execPath, [serverEntry], {
  cwd: path.dirname(path.dirname(serverEntry)),
  env,
  stdio: ['pipe', 'pipe', 'pipe'],
});

let buffer = '';
let stderr = '';
let requestId = 0;
const messages = new Map();
child.stderr.on('data', chunk => {
  stderr += chunk.toString();
});
child.stdout.setEncoding('utf8');
child.stdout.on('data', chunk => {
  buffer += chunk;
  while (buffer.includes('\n')) {
    const at = buffer.indexOf('\n');
    const line = buffer.slice(0, at).trim();
    buffer = buffer.slice(at + 1);
    if (line) {
      const msg = JSON.parse(line);
      if (msg.id) messages.set(msg.id, msg);
    }
  }
});

async function rpc(method, params) {
  const id = ++requestId;
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
  const start = Date.now();
  while (Date.now() - start < 120000) {
    if (messages.has(id)) {
      const reply = messages.get(id);
      messages.delete(id);
      assert(!reply.error, JSON.stringify(reply.error));
      return reply.result;
    }
    assert.equal(child.exitCode, null, stderr);
    await new Promise(resolve => setTimeout(resolve, 20));
  }
  throw new Error(`MCP timeout waiting for ${method}`);
}

async function call(name, args = {}) {
  const result = await rpc('tools/call', { name, arguments: args });
  assert(!result.isError, JSON.stringify(result.structuredContent || result.content));
  return result;
}

const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');

async function applyPublishIdempotent(planDigest, operationId, templateId) {
  const maxAttempts = 6;
  const relaxedFiles = new Set();
  try {
    let last = null;
    for (let attempt = 1; attempt <= maxAttempts; attempt++) {
      const res = (
        await call('figure_library_apply_publish', {
          planDigest,
          operationId,
          confirmPolicyWarnings: true,
        })
      ).structuredContent;
      last = res;
      const code = res?.envelope?.code;
      const errText = JSON.stringify(res);
      if (code === 'published_to_local' || errText.includes('already complete')) {
        return res;
      }
      if (code === 'operation_failed' && (errText.includes('EEXIST') || errText.includes('EACCES') || errText.includes('EPERM'))) {
        for (const match of errText.matchAll(/(?:\/|[A-Za-z]:\\)[^\s'"]+?(?:\.(?:json|png|jpg|jpeg|webp|gif|r|py|md|qmd|txt))/gi)) {
          await chmod(match[0], 0o644).catch(() => undefined);
          relaxedFiles.add(match[0]);
        }
        await new Promise(resolve => setTimeout(resolve, 200 * attempt));
        continue;
      }
      throw new Error(`Publish failed for ${templateId}: ${errText}`);
    }
    throw new Error(`Exhausted retries for ${templateId}: ${JSON.stringify(last)}`);
  } finally {
    for (const p of relaxedFiles) {
      await chmod(p, 0o444).catch(() => undefined);
    }
  }
}

let mainErr = null;
try {
  const init = await rpc('initialize', {
    protocolVersion: '2025-06-18',
    capabilities: {},
    clientInfo: { name: 'plotagent-sfl-bridge', version: '1.0.0' },
  });
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');
  assert(init?.serverInfo?.version, 'Missing serverInfo.version from SFL MCP');

  if (tempStateDir) {
    const bindGlobal = (await call('figure_library_plan_bind_global', { libraryDirectory: path.join(tempStateDir, 'library') })).structuredContent;
    const appliedGlobal = (
      await call('figure_library_apply_bind_global', {
        planDigest: bindGlobal.plan.planDigest,
        operationId: 'preflight-bind-global',
      })
    ).structuredContent;
    assert.equal(appliedGlobal.envelope.outcome, 'applied');

    const bindWs = (await call('figure_library_plan_bind_workspace', { workspaceDirectory: path.join(tempStateDir, 'workspace') })).structuredContent;
    const appliedWs = (
      await call('figure_library_apply_bind_workspace', {
        planDigest: bindWs.plan.planDigest,
        operationId: 'preflight-bind-workspace',
      })
    ).structuredContent;
    assert.equal(appliedWs.envelope.outcome, 'applied');
  }

  const before = (await call('figure_library_source_status')).structuredContent;
  await writeFile(path.join(opts.outDir, 'source-status-before.json'), JSON.stringify(before, null, 2));

  const allCandidates = JSON.parse(await readFile(path.resolve(opts.candidates), 'utf8'));
  const candidates = opts.mode === 'preflight' ? allCandidates.slice(0, Math.max(1, opts.preflightLimit)) : allCandidates;
  const completed = [];

  for (const candidate of candidates) {
    const operationId = `${opts.mode === 'preflight' ? 'preflight-' : ''}${opts.operationPrefix}-${candidate.templateId}`;
    const journalPath = path.join(before.library.root, 'store', 'operations', 'unified-publications', `${sha256(operationId)}.json`);
    let previous = null;
    try {
      previous = JSON.parse(await readFile(journalPath, 'utf8'));
    } catch (err) {
      if (err.code !== 'ENOENT') throw err;
    }

    if (previous?.stage === 'complete' && previous.prepared?.planDigest) {
      const replay = await applyPublishIdempotent(previous.prepared.planDigest, operationId, candidate.templateId);
      completed.push({ templateId: candidate.templateId, replay: true, release: replay.result?.release });
      continue;
    }
    if (previous && previous.stage !== 'complete' && previous.prepared?.planDigest) {
      const resumed = await applyPublishIdempotent(previous.prepared.planDigest, operationId, candidate.templateId);
      completed.push({ templateId: candidate.templateId, resumed: true, release: resumed.result?.release });
      continue;
    }

    const planRes = await call('figure_library_plan_publish', { target: 'local', candidate });
    const planned = planRes.structuredContent;
    assert.equal(planned.envelope.code, 'publish_plan_ready', JSON.stringify({ id: candidate.templateId, planned }));
    const openBlocking = (planned.technical?.review?.blockingGates || []).filter(g => g.status === 'open');
    assert.equal(openBlocking.length, 0, JSON.stringify({ id: candidate.templateId, openBlocking }));
    assert.equal((planned.technical?.review?.validationErrors || []).length, 0, JSON.stringify({ id: candidate.templateId, errors: planned.technical?.review?.validationErrors }));

    const applied = await applyPublishIdempotent(planned.plan.planDigest, operationId, candidate.templateId);
    assert.equal(applied.result.localPublished, true);
    completed.push({ templateId: candidate.templateId, release: applied.result.release, planDigest: planned.plan.planDigest });
    if (completed.length % 25 === 0 || completed.length === candidates.length) {
      console.log(JSON.stringify({ published: completed.length, total: candidates.length, templateId: candidate.templateId }));
    }
  }

  const after = (await call('figure_library_source_status')).structuredContent;
  await writeFile(path.join(opts.outDir, 'source-status-after.json'), JSON.stringify(after, null, 2));
  await writeFile(path.join(opts.outDir, 'completed.json'), JSON.stringify(completed, null, 2));
  const summary = {
    mode: opts.mode,
    serverVersion: init.serverInfo.version,
    publishedCountThisRun: completed.length,
    beforeLibrary: { publishedCount: before.library.publishedCount, workingCount: before.library.workingCount },
    afterLibrary: { publishedCount: after.library.publishedCount, workingCount: after.library.workingCount },
  };
  await writeFile(path.join(opts.outDir, 'summary.json'), JSON.stringify(summary, null, 2));
  console.log('SUMMARY:', JSON.stringify(summary));
} catch (err) {
  mainErr = err;
  console.error('ERROR:', err);
} finally {
  child.kill();
  await writeFile(path.join(opts.outDir, 'mcp.stderr.log'), stderr).catch(() => undefined);
  if (tempStateDir) {
    await rm(tempStateDir, { recursive: true, force: true }).catch(() => undefined);
  }
}
if (mainErr) process.exit(1);
