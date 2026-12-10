#!/usr/bin/env python3
"""cherry-pick v3.2 离线审阅工作台 HTML 构建器。

底层外壳架构（v3.2 恢复 answer-me-with-html 原生底盘）：
  - 默认（--shell auto）：自动发现本机已安装的 answer-me-with-html（am.mjs）+ Node.js，
    调用其原生引擎生成纸张/图纸/卡片主题、明暗模式、卡片级评论、段落级标注与一键回复汇总，
    再叠加轻量双栏连续流布局；若当前环境未安装 Node.js 或 am.mjs，自动降级为内置纯 Python 离线外壳。
  - 左栏：本课题从头到尾连贯串联的单一分析主线流，通过显式 card_role（manuscript / process / wetlab / gap_bridge）
    与克制的主题强调条、明确角色角标稳定区分「★ 论文终图」与「过程辅图」，并内置全终图误标护栏。
  - 右栏：核心参考文献完整未裁剪原图 + 精确 Panel 锚点 + 教程依据，随左栏实时联动。

用法：
  1) 初始化最小增量配置模板：
     python build_workbench.py --init ./my_workbench
  2) 构建单文件离线 HTML（支持单节点增量快检与全套终版）：
     python build_workbench.py --config ./my_workbench/workbench.json --out ./my_workbench/review.html
  3) 同时生成小于 4.8 MiB 的压缩镜像（需安装 Pillow）：
     python build_workbench.py --config ./my_workbench/workbench.json --out ./review.html --mirror ./review_mirror.html
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SKILL_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_ROOT / "assets"

PROJECT_SIDE_KEYS = {
    "canonical_fn",
    "code_snippet",
    "source_method",
    "preview",
    "pdf",
    "source_pdf",
    "package",
}

BACKEND_LEAK_PATTERNS = [
    (re.compile(r"[A-Za-z]:\\(?:Users|Desktop|hwdata|CodexData|anaconda3)\\", re.I), "Windows 绝对路径"),
    (re.compile(r"/hwdata/home/|/Users/[^/\s]+/|/home/[^/\s]+/Project/"), "Unix 绝对路径"),
    (re.compile(r"\b\w+\.(?:py|R|Rmd|rds|h5ad|tsv|csv|sh|slurm)\b"), "脚本或内部数据文件名"),
    (re.compile(r"\b(?:canonical_fn|code_snippet|source_method)\b"), "内部配置字段名"),
]

# 拦截仅复述“画了什么图”却没有核心意义与主线作用的浅层 bio_meaning
SHALLOW_BIO_MEANING_RX = re.compile(
    r"^(?:本图|该图|此图)?(?:主要)?(?:展示|显示|绘制|画出|列出|汇总|呈现|对比)了?.{0,42}(?:热图|点图|散点图|气泡图|箱线图|柱状图|小提琴图|UMAP|拟时序|分布图|森林图|条形图|折线图|表达差异|表达分布)(?:[，,；;。.]?(?:颜色越[红深浅高]|点越大|横轴为|纵轴为|用于后续分析|供后续参考).{0,40})?[。.]?$"
)
CIRCLED_NUM_RX = re.compile(r"[①②③④⑤⑥⑦⑧⑨⑩]")
CIRCLED_SPLIT_RX = re.compile(r"(?=[①②③④⑤⑥⑦⑧⑨⑩])")
PAREN_NUM_SPLIT_RX = re.compile(r"(?:^|(?<=[；;。:\s]))(?=[（(][1-9][）)])")

# 翻译腔与 AI 味高频违和词提示（覆盖死物配活人动词、单字压动词、翻译腔、生造黑话）
AI_COPY_SMELL_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"柱\s*[0-9一二三四五六七八九十]+"), "「柱 N」是英文 Pillar 的生硬直译，请改为中文科研常用的「第 1 部分 / 第 2 部分」"),
    (re.compile(r"(?:受体|预存)门控"), "非离子通道语境禁用「门控」（gating 直译），请改为「受体筛选 / 预存受体」"),
    (re.compile(r"聚类的?粒度"), "「粒度」是 granularity 直译，中文生信规范用「分辨率」"),
    (re.compile(r"工作方式是提供"), "英文句式直译，建议改为「主要通过……发挥作用」"),
    (re.compile(r"(?:^|[\s：:，,（(|])(?:锁|锚)\s*[A-Za-z][A-Za-z0-9_-]*"), "避免把名词硬压成单字动词（如「锁 GeneX」），请补回正常动宾如「筛选出 / 找出 / 指向」"),
    (re.compile(r"(?:窒息|扼杀)了.{0,8}(?:呼吸|咽喉)|(?:织进|拧成|撬动|撕开|倒逼|赋能).{0,10}(?:主线|论点|重塑|缺口|机制|分析|研究)"), "避免给无生命对象配活人动作动词或空洞口号词，请按顺畅的因果逻辑直白表述"),
    (re.compile(r"(?:纯单敲|(?<!亚群)(?<!细胞)(?<!群)内重编程|立项锚点|主线卡位|证据链联动|全流程口径|双料门禁|防漂移闭环|锚点块|脱敏底账|降级梯队|立骨架|定终图|探阳性)"), "避免生造拼词或内部黑话，请改为日常直白的科研表达（如「单 TF 虚拟敲除」「亚群内重编程」「研究起点」「相关图」「分析方法」）"),
]

# 常见高门槛生信/统计陌生术语：首次在页面出现时需在 term_notes 或紧邻正文给出大白话解释
JARGON_EXPLAIN_TERMS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Kitagawa–Oaxaca 分解", re.compile(r"Kitagawa|Oaxaca", re.I)),
    ("pseudobulk（伪批量）", re.compile(r"\bpseudobulk\b", re.I)),
    ("cNMF", re.compile(r"\bcNMF\b")),
    ("CellOracle", re.compile(r"\bCellOracle\b", re.I)),
    ("NicheNet", re.compile(r"\bNicheNet\b", re.I)),
    ("LIANA", re.compile(r"\bLIANA\+?\b")),
    ("SCENIC / regulon", re.compile(r"\b(?:SCENIC|regulon)\b", re.I)),
    ("Ro/e", re.compile(r"\bRo/e\b")),
    ("hdWGCNA", re.compile(r"\bhdWGCNA\b", re.I)),
    ("GSVA / ssGSEA", re.compile(r"\b(?:GSVA|ssGSEA)\b")),
    ("BayesPrism", re.compile(r"\bBayesPrism\b", re.I)),
    ("inferCNV", re.compile(r"\binferCNV\b", re.I)),
)
PLAIN_EXPLAIN_CUE_RX = re.compile(
    r"(?:说白了|也就是|换句话说|意思是|通俗|简单说|简单来说|拆成|指的是|是指|用来|把.{1,16}(?:拆|分|算|合|压)|[（(][^）)\n]{4,50}[）)])"
)

BASE_THEME_CSS = """/* Standalone base theme tokens (blueprint drafting default; zero external runtime dependency) */
:root{
  --ink:#1b2430;--ink-2:#4b5563;--ink-3:#7b8494;
  --paper:#ffffff;--bg:#f6f8fb;--fill:#eef2f7;--line-2:#d6dae1;
  --accent:#1d5fbf;--accent-bg:#e8f0fc;--warn:#b7791f;--warn-bg:#fff5e0;
  --font-sans:system-ui,-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  --am-scale:1;
}
html[data-mode="dark"]{
  --ink:#eceae4;--ink-2:#b6b0a3;--ink-3:#7c7669;
  --paper:#1d1f23;--bg:#141619;--fill:#262930;--line-2:#383c46;
  --accent:#78aef9;--accent-bg:#1e2d44;--warn:#e5a94c;--warn-bg:#382c16;
}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:var(--bg);font-family:var(--font-sans)}
.am-panel{border:1px solid var(--line-2);border-radius:2px;background:var(--paper);overflow:hidden}
.am-panel-head{display:flex;align-items:center;border-bottom:1px solid var(--line-2);background:var(--paper)}
.am-panel-head h2{margin:0;color:var(--ink)}
.am-panel-body{padding:12px 16px 14px}
.am-md p{margin:0 0 10px;color:var(--ink);font-size:calc(14px * var(--rv-s,1));line-height:1.65}
.am-md p:last-child{margin-bottom:0}
.am-md ul{margin:6px 0 10px;padding-left:20px;color:var(--ink);font-size:calc(14px * var(--rv-s,1));line-height:1.6}
.am-figure{margin:10px 0;text-align:center}
.am-figure img{display:block;max-width:100%;height:auto;margin:0 auto;border-radius:6px;border:1px solid var(--line-2);background:#fff;cursor:zoom-in}
.am-figure figcaption{margin-top:6px;color:var(--ink-2);font-size:calc(12px * var(--rv-s,1));line-height:1.45;text-align:left}
.am-toolbar button,.am-toolbar select,.am-btn{font:500 calc(13px * var(--rv-s,1))/1.3 var(--font-sans);color:var(--ink);background:var(--paper);border:1px solid var(--line-2);border-radius:6px;padding:4px 9px;cursor:pointer}
.am-toolbar button:hover,.am-btn:hover{background:var(--fill)}
.am-pick{position:relative;display:inline-flex;align-items:center;gap:6px;font-size:calc(13px * var(--rv-s,1));color:var(--ink-2)}
.source-drawer,.review-zh-caption{margin-top:10px;border:1px solid var(--line-2);border-radius:8px;background:var(--bg);font-size:calc(12.5px * var(--rv-s,1))}
.source-drawer>summary,.review-zh-caption>summary{cursor:pointer;padding:7px 12px;color:var(--ink-2);font-weight:600;user-select:none}
.source-drawer-body,.review-zh-caption-text{padding:8px 12px 10px;border-top:1px solid var(--line-2);color:var(--ink);line-height:1.6;white-space:pre-wrap}
"""

STANDALONE_TOOLBAR_JS = """(() => {
  const root = document.documentElement;
  const modeSel = document.querySelector('select[data-am="mode"]');
  const applyMode = v => {
    const val = (v === 'dark' || v === 'light') ? v : (matchMedia('(prefers-color-scheme:dark)').matches ? 'dark' : 'light');
    root.setAttribute('data-mode', val);
  };
  if (modeSel) {
    modeSel.addEventListener('change', () => { applyMode(modeSel.value); });
    applyMode(modeSel.value);
  }
  let scale = 1.0;
  const applyScale = next => {
    scale = Math.max(0.8, Math.min(1.5, Math.round(next * 10) / 10));
    root.style.setProperty('--am-scale', String(scale));
    window.dispatchEvent(new Event('am-scale'));
  };
  const down = document.querySelector('[data-am="scale-down"]');
  const up = document.querySelector('[data-am="scale-up"]');
  if (down) down.addEventListener('click', () => applyScale(scale - 0.1));
  if (up) up.addEventListener('click', () => applyScale(scale + 0.1));
})();"""


VALID_CARD_ROLES = {"manuscript", "process", "wetlab", "gap_bridge"}


def sha256_b64(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def discover_am_script(explicit: Path | None = None) -> Path | None:
    """宿主中立地定位本机 answer-me-with-html 的 am.mjs 脚本。"""
    candidates: list[Path] = []
    if explicit:
        candidates.append(explicit.expanduser())
    env_path = os.environ.get("AM_MJS", "").strip()
    if env_path:
        candidates.append(Path(env_path).expanduser())
    candidates.append(SKILL_ROOT.parent / "answer-me-with-html" / "scripts" / "am.mjs")
    home = Path.home()
    for pattern in (
        ".*/skills/answer-me-with-html/scripts/am.mjs",
        ".*/*/skills/answer-me-with-html/scripts/am.mjs",
    ):
        try:
            candidates.extend(sorted(home.glob(pattern)))
        except OSError:
            pass
    for cand in candidates:
        try:
            if cand.is_file():
                return cand.resolve()
        except OSError:
            continue
    return None


def _strip_unused_toolbar_controls(toolbar_html: str) -> str:
    """移除不适用于离线工作台的复制源稿/更新提醒/导出按钮，保留主题、明暗、字号、标注与回复。"""
    cleaned = re.sub(
        r'<button\b[^>]*\bdata-am="(?:update|copy|export)"[^>]*>.*?</button>',
        "",
        toolbar_html,
        flags=re.S,
    )
    return cleaned


def load_am_shell(title: str, subtitle: str, am_script: Path) -> dict[str, Any]:
    """调用 answer-me-with-html（am.mjs）渲染最小种子，提取原生样式、工具栏与评论/标注/回复运行时。"""
    node_bin = shutil.which("node")
    if not node_bin:
        raise RuntimeError("未找到 node 可执行文件，无法调用 answer-me-with-html 原生外壳")

    safe_title = re.sub(r"[\r\n]+", " ", title or "科研主线审阅工作台").strip().replace('"', "'")
    safe_sub = re.sub(r"[\r\n]+", " ", subtitle or "").strip().replace('"', "'")
    seed_lines = [
        "---",
        "template: doc",
        "theme: blueprint",
        f'title: "{safe_title}"',
    ]
    if safe_sub:
        seed_lines.append(f'subtitle: "{safe_sub}"')
    seed_lines.extend([
        "lang: zh",
        "style: off",
        "---",
        "",
        "## P1 种子占位",
        "",
        "占位段落。",
        "",
    ])
    seed_md = "\n".join(seed_lines)

    with tempfile.TemporaryDirectory(prefix="sci_wb_am_") as td:
        td_path = Path(td)
        md_path = td_path / "seed.md"
        out_path = td_path / "seed.html"
        md_path.write_text(seed_md, encoding="utf-8")
        proc = subprocess.run(
            [node_bin, str(am_script), "render", str(md_path), "--no-open", "-o", str(out_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if proc.returncode != 0 or not out_path.is_file():
            raise RuntimeError(
                f"answer-me-with-html 渲染外壳失败（rc={proc.returncode}）：{(proc.stderr or proc.stdout).strip()[:400]}"
            )
        rendered = out_path.read_text(encoding="utf-8")

    styles = re.findall(r"<style[^>]*>(.*?)</style>", rendered, flags=re.S)
    m_toolbar = re.search(r'<div\s+class="am-toolbar"[^>]*>.*?</div>', rendered, flags=re.S)
    scripts: list[str] = []
    for attrs, body in re.findall(r"<script([^>]*)>(.*?)</script>", rendered, flags=re.S):
        if "application/json" in attrs.lower():
            continue
        if body.strip():
            scripts.append(body)

    if not styles or not m_toolbar or not scripts:
        raise RuntimeError("未能从 answer-me-with-html 输出中完整提取样式、工具栏或运行时脚本")

    return {
        "styles": styles,
        "toolbar_html": _strip_unused_toolbar_controls(m_toolbar.group(0)),
        "scripts": scripts,
    }


def resolve_card_role(step: dict[str, Any]) -> tuple[str, bool, str]:
    """统一解析卡片角色（card_role）、是否为论文终图（is_manuscript_fig）与卡片类型（kind）。"""
    raw_role = str(step.get("card_role", "")).strip().lower()
    kind = str(step.get("kind", "computational")).strip().lower() or "computational"
    explicit_ms = step.get("is_manuscript_fig")
    fig_id = str(step.get("figure_id", "")).strip()

    if raw_role:
        if raw_role not in VALID_CARD_ROLES:
            raise ValueError(
                f"步骤 {step.get('step_id')!r} 的 card_role={raw_role!r} 非法，仅允许：{', '.join(sorted(VALID_CARD_ROLES))}"
            )
        if raw_role == "manuscript":
            return "manuscript", True, kind if kind != "wetlab" else "computational"
        if raw_role == "process":
            return "process", False, kind
        if raw_role == "wetlab":
            is_ms = True if explicit_ms is None else bool(explicit_ms)
            return "wetlab", is_ms, "wetlab"
        # gap_bridge
        is_ms = False if explicit_ms is None else bool(explicit_ms)
        return "gap_bridge", is_ms, "gap_bridge"

    # 向后兼容未显式填写 card_role 的配置
    if kind == "wetlab":
        is_ms = True if explicit_ms is None else bool(explicit_ms)
        return "wetlab", is_ms, "wetlab"
    if kind == "gap_bridge":
        is_ms = False if explicit_ms is None else bool(explicit_ms)
        return "gap_bridge", is_ms, "gap_bridge"
    is_ms = bool(fig_id) if explicit_ms is None else bool(explicit_ms)
    return ("manuscript" if is_ms else "process"), is_ms, kind


def probe_image_size(raw: bytes) -> tuple[int, int, str]:
    """纯标准库探测 PNG/JPEG/WEBP 像素尺寸与 MIME，不依赖 Pillow。"""
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
        w, h = struct.unpack(">II", raw[16:24])
        return w, h, "image/png"
    if raw[:2] == b"\xff\xd8":
        i = 2
        n = len(raw)
        while i + 9 < n:
            if raw[i] != 0xFF:
                i += 1
                continue
            marker = raw[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", raw[i + 5 : i + 9])
                return w, h, "image/jpeg"
            if i + 4 > n:
                break
            seg_len = struct.unpack(">H", raw[i + 2 : i + 4])[0]
            if seg_len < 2:
                break
            i += 2 + seg_len
        return 1200, 800, "image/jpeg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return 1200, 800, "image/webp"
    raise ValueError("不支持的图片格式（请使用 PNG、JPEG 或 WEBP）")


def encode_image_data_uri(path: Path, compress_max_w: int | None = None, quality: int = 72) -> tuple[str, int, int]:
    if not path.is_file():
        raise FileNotFoundError(f"找不到图片文件: {path}")
    raw = path.read_bytes()
    if compress_max_w is None:
        w, h, mime = probe_image_size(raw)
        return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii"), w, h
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("生成压缩镜像需要安装 Pillow（主版离线 HTML 不需要 Pillow）") from exc
    with Image.open(io.BytesIO(raw)) as im:
        w, h = im.size
        if w > compress_max_w:
            nh = max(1, round(h * compress_max_w / w))
            im = im.resize((compress_max_w, nh), Image.Resampling.LANCZOS)
        if im.mode in ("RGBA", "LA", "P"):
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[3])
            rgb = bg
        else:
            rgb = im.convert("RGB")
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=quality, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii"), rgb.size[0], rgb.size[1]


def render_inline_md(text: str) -> str:
    """安全渲染简明加粗与换行，全部先做 HTML 转义。"""
    escaped = html.escape(text.strip())
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    return escaped


def render_paragraphs(text: str) -> str:
    parts = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    return "".join(f"<p>{render_inline_md(p)}</p>" for p in parts)


def check_no_backend_leak(texts: list[tuple[str, str]], allow_leaks: bool = False) -> list[str]:
    findings: list[str] = []
    for loc, txt in texts:
        if not txt:
            continue
        for rx, label in BACKEND_LEAK_PATTERNS:
            m = rx.search(txt)
            if m:
                findings.append(f"[{loc}] 疑似泄露{label}: {m.group(0)!r}")
    if findings and not allow_leaks:
        raise ValueError("前端文案或配置检测到后端信息泄露：\n  - " + "\n  - ".join(findings))
    return findings


def validate_public_config(obj: Any) -> None:
    if isinstance(obj, dict):
        bad = PROJECT_SIDE_KEYS & obj.keys()
        if bad:
            raise ValueError(f"#review-config 含禁止写入前端的项目端字段: {', '.join(sorted(bad))}")
        for v in obj.values():
            validate_public_config(v)
    elif isinstance(obj, list):
        for item in obj:
            validate_public_config(item)


def _merge_matches(primary: list[dict[str, str]], secondary: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str]] = set()
    out: list[dict[str, str]] = []
    for item in primary + secondary:
        key = (item["ref_key"], item["target_panel"])
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def format_ref_panel_code(ref_code: str, target_panel: str) -> str:
    """将文献编号（如 R1）与目标 Panel（如 Panel B / Fig. 2B）组合为简短代号（如 R1-B）。"""
    tp = (target_panel or "").strip()
    if not tp:
        return ref_code
    m = re.match(r"^(?:Panels?|Subpanels?)\s+([A-Za-z0-9]+(?:[\-–—][A-Za-z0-9]+)?)$", tp, re.I)
    if m:
        return f"{ref_code}-{m.group(1)}"
    m = re.match(r"^(?:Fig(?:ure)?\.?\s*\d+)([A-Za-z](?:[\-–—](?:\d+)?[A-Za-z])?)$", tp, re.I)
    if m:
        return f"{ref_code}-{m.group(1)}"
    if re.fullmatch(r"[A-Za-z](?:[\-–—][A-Za-z])?", tp):
        return f"{ref_code}-{tp}"
    return f"{ref_code} · {tp}"


def _normalize_unified_nodes(
    nodes_list: list[dict[str, Any]],
    panels_list: list[dict[str, Any]],
    groups_list: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """把原生 nodes 与历史 panels 平滑融合为单一连续逻辑流。"""
    panel_by_id = {p["panel_id"]: p for p in panels_list}
    consumed_panels: set[str] = set()
    unified_nodes: list[dict[str, Any]] = []

    for nd in nodes_list:
        raw_steps = nd.get("steps") or []
        if not raw_steps:
            continue
        merged_steps: list[dict[str, Any]] = []
        for st in raw_steps:
            step = dict(st)
            lpid = step.get("linked_panel_id")
            linked = panel_by_id.get(lpid) if lpid else None
            alias_ids = list(step.get("alias_ids") or [])

            if linked:
                consumed_panels.add(linked["panel_id"])
                if linked["panel_id"] not in alias_ids:
                    alias_ids.append(linked["panel_id"])
                step["is_manuscript_fig"] = True
                if not step.get("figure_id"):
                    step["figure_id"] = str(linked.get("figure_id", "")).strip()
                if not step.get("kind") and linked.get("kind"):
                    step["kind"] = linked["kind"]
                if not step.get("status") and linked.get("status"):
                    step["status"] = linked["status"]

                # 若过程初版图与论文终图不同，以论文终图为主图、初版图折叠保留，确保因果视觉不丢失
                p_img = linked.get("image")
                s_img = step.get("image")
                if p_img:
                    if s_img and str(s_img) != str(p_img):
                        step["draft_image"] = s_img
                        step["draft_figure_note"] = str(step.get("figure_note", "")).strip()
                    step["image"] = p_img
                    if linked.get("figure_note"):
                        step["figure_note"] = linked["figure_note"]

                if linked.get("reading") and not step.get("reading"):
                    step["reading"] = linked["reading"]
                if linked.get("caution") and not step.get("caution"):
                    step["caution"] = linked["caution"]
                if linked.get("ppt_content") and not step.get("ppt_content"):
                    step["ppt_content"] = linked["ppt_content"]
                if linked.get("ppt_takeaway") and not step.get("ppt_takeaway"):
                    step["ppt_takeaway"] = linked["ppt_takeaway"]
                if linked.get("bio_meaning") and not step.get("bio_meaning"):
                    step["bio_meaning"] = linked["bio_meaning"]
                if linked.get("key_metrics") and not step.get("key_metrics"):
                    step["key_metrics"] = linked["key_metrics"]
                p_methods = str(linked.get("analysis_methods", "")).strip()
                s_methods = str(step.get("analysis_methods") or step.get("method_note") or "").strip()
                if p_methods and s_methods and p_methods != s_methods:
                    step["method_note"] = s_methods + "\n\n" + p_methods
                elif p_methods:
                    step["method_note"] = p_methods

                # 合并参考文献匹配（保留诚实空列表语义）
                if "matches" in step and "matches" in linked:
                    step["_raw_matches_secondary"] = linked.get("matches") or []
                elif "matches" not in step and "matches" in linked:
                    step["matches"] = linked.get("matches") or []

            # 统一解析显式 card_role（manuscript / process / wetlab / gap_bridge）并兼容旧字段
            role, is_ms, resolved_kind = resolve_card_role(step)
            fig_id = str(step.get("figure_id", "")).strip()
            step["card_role"] = role
            step["is_manuscript_fig"] = is_ms
            step["kind"] = resolved_kind
            step["figure_id"] = fig_id
            step["alias_ids"] = alias_ids
            merged_steps.append(step)

        unified_nodes.append({**nd, "steps": merged_steps})

    # 将未被任何节点步骤吸收的独立 panels（含纯 panels 旧版配置）按 paper_groups 顺序接到连续流中
    unlinked_panels = [p for p in panels_list if p["panel_id"] not in consumed_panels]
    if unlinked_panels:
        if not groups_list:
            seen_g: list[str] = []
            for p in unlinked_panels:
                g = str(p.get("group", "fig1"))
                if g not in seen_g:
                    seen_g.append(g)
            groups_list = [{"group_id": g, "label": g} for g in seen_g]

        used_in_groups: set[str] = set()
        for grp in groups_list:
            gid = str(grp["group_id"])
            g_items = [p for p in unlinked_panels if str(p.get("group", "fig1")) == gid]
            if not g_items:
                continue
            g_steps: list[dict[str, Any]] = []
            for p in g_items:
                used_in_groups.add(p["panel_id"])
                fid = str(p.get("figure_id", p["panel_id"])).strip()
                kind = str(p.get("kind", "")).strip()
                if not kind and str(p["panel_id"]).startswith("panel-W"):
                    kind = "wetlab"
                g_steps.append({
                    "step_id": p["panel_id"],
                    "step_no": str(p.get("nav_label") or fid),
                    "title": p["title"],
                    "tutorial_chapter": "",
                    "tutorial_step_idx": -1,
                    "is_manuscript_fig": True,
                    "figure_id": fid,
                    "status": str(p.get("status", "locked")),
                    "kind": kind or "computational",
                    "image": p.get("image"),
                    "figure_note": p.get("figure_note", ""),
                    "reading": p.get("reading", ""),
                    "caution": p.get("caution", ""),
                    "ppt_content": p.get("ppt_content", ""),
                    "ppt_takeaway": p.get("ppt_takeaway", ""),
                    "bio_meaning": p.get("bio_meaning", ""),
                    "key_metrics": p.get("key_metrics", []),
                    "method_note": p.get("analysis_methods", ""),
                    "matches": p.get("matches", []),
                    "alias_ids": [],
                })
            unified_nodes.append({
                "node_id": f"grp-{gid}",
                "nav_label": str(grp.get("label", gid)),
                "title": str(grp.get("label", gid)),
                "status": "locked",
                "steps": g_steps,
            })

        leftover = [p for p in unlinked_panels if p["panel_id"] not in used_in_groups]
        if leftover:
            extra_steps = []
            for p in leftover:
                fid = str(p.get("figure_id", p["panel_id"])).strip()
                extra_steps.append({
                    "step_id": p["panel_id"],
                    "step_no": str(p.get("nav_label") or fid),
                    "title": p["title"],
                    "tutorial_chapter": "",
                    "tutorial_step_idx": -1,
                    "is_manuscript_fig": True,
                    "figure_id": fid,
                    "status": str(p.get("status", "locked")),
                    "kind": str(p.get("kind", "computational")),
                    "image": p.get("image"),
                    "figure_note": p.get("figure_note", ""),
                    "reading": p.get("reading", ""),
                    "caution": p.get("caution", ""),
                    "ppt_content": p.get("ppt_content", ""),
                    "ppt_takeaway": p.get("ppt_takeaway", ""),
                    "bio_meaning": p.get("bio_meaning", ""),
                    "key_metrics": p.get("key_metrics", []),
                    "method_note": p.get("analysis_methods", ""),
                    "matches": p.get("matches", []),
                    "alias_ids": [],
                })
            unified_nodes.append({
                "node_id": "grp-extra",
                "nav_label": "补充正图",
                "title": "补充正图",
                "status": "locked",
                "steps": extra_steps,
            })

    return unified_nodes


def _split_numbered_items(text: str) -> tuple[str, list[str]]:
    """信息映射（Information Mapping）自动切分：把段落内塞入的 ①②③ / (1)(2) / 换行要点拆成导语与结构化列表。"""
    s = (text or "").strip()
    if not s:
        return "", []
    if "①" in s and "②" in s:
        parts = [p.strip() for p in CIRCLED_SPLIT_RX.split(s) if p.strip()]
        lead = ""
        items: list[str] = []
        for p in parts:
            if CIRCLED_NUM_RX.match(p):
                cleaned = re.sub(r"^[①②③④⑤⑥⑦⑧⑨⑩]\s*", "", p).strip().rstrip("；;")
                if cleaned:
                    items.append(cleaned)
            else:
                lead = (lead + " " + p).strip() if lead else p
        lead = lead.rstrip("：:；;")
        if len(items) >= 2:
            return lead, items
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    if len(lines) >= 2 and sum(1 for ln in lines if re.match(r"^[-•*]\s+", ln)) >= 2:
        lead_parts: list[str] = []
        items = []
        for ln in lines:
            if re.match(r"^[-•*]\s+", ln):
                items.append(re.sub(r"^[-•*]\s+", "", ln).strip())
            elif not items:
                lead_parts.append(ln)
            else:
                items[-1] += " " + ln
        return " ".join(lead_parts).rstrip("：:"), items
    if re.search(r"[（(]1[）)]", s) and re.search(r"[（(]2[）)]", s):
        parts = [p.strip() for p in PAREN_NUM_SPLIT_RX.split(s) if p.strip()]
        lead = ""
        items = []
        for p in parts:
            if re.match(r"^[（(][1-9][）)]", p):
                cleaned = re.sub(r"^[（(][1-9][）)]\s*", "", p).strip().rstrip("；;")
                if cleaned:
                    items.append(cleaned)
            else:
                lead = (lead + " " + p).strip() if lead else p
        lead = lead.rstrip("：:；;")
        if len(items) >= 2:
            return lead, items
    return s, []


def _extract_lead_sentence(text: str, max_len: int = 95) -> tuple[str, str]:
    """倒金字塔（Inverted Pyramid）提取首句导语与其余详述，防止首屏出现长文字墙。"""
    s = re.sub(r"\s+", " ", (text or "").strip())
    if len(s) <= max_len:
        return s, ""
    for idx in range(18, min(len(s), max_len + 40)):
        if s[idx] == "。" and idx < len(s) - 6:
            return s[: idx + 1].strip(), s[idx + 1 :].strip()
    for idx in range(18, min(len(s), max_len + 20)):
        if s[idx] in "；;：:" and idx < len(s) - 10:
            lead = s[:idx].strip()
            rem = s[idx + 1 :].strip()
            return (lead + "。" if not lead.endswith(("。", ".", "！", "？")) else lead), rem
    cut = max_len
    for idx in range(max_len, max(30, max_len - 25), -1):
        if s[idx] in "，,；; ":
            cut = idx
            break
    return s[:cut].rstrip("，,；; ") + "…", s


def _check_ai_copy_smells(
    texts: list[tuple[str, str]],
    explained_terms: set[str] | None = None,
) -> None:
    """排查典型翻译腔、AI 味六大高频违和点（含超级长难句）与首次出现未解释的陌生术语。"""
    seen: set[tuple[str, str]] = set()
    seen_long_loc: set[str] = set()
    explained_joined = " ".join(explained_terms or set())

    for loc, txt in texts:
        if not txt or loc.startswith(("ref:", "reference:")) or ":figure_note" in loc:
            continue
        for rx, advice in AI_COPY_SMELL_RULES:
            m = rx.search(txt)
            if not m:
                continue
            key = (loc, m.group(0))
            if key in seen:
                continue
            seen.add(key)
            print(f"WARN: AI_COPY_SMELL [{loc}] 命中 {m.group(0)!r}：{advice}", file=sys.stderr)

        if loc not in seen_long_loc and ":method_note" not in loc:
            for sent in re.split(r"[。！？\n]+", txt):
                s_clean = sent.strip()
                if len(s_clean) > 110 and "；" not in s_clean and ";" not in s_clean:
                    seen_long_loc.add(loc)
                    print(
                        f"WARN: AI_COPY_SMELL [{loc}] 单句长 {len(s_clean)} 字（建议拆成两三句短话，让读者一眼看懂）：{s_clean[:36]}…",
                        file=sys.stderr,
                    )
                    break

    full_prose = "\n".join(
        txt for loc, txt in texts if txt and not loc.startswith(("ref:", "reference:")) and ":figure_note" not in loc
    )
    for label, rx in JARGON_EXPLAIN_TERMS:
        if rx.search(explained_joined):
            continue
        m = rx.search(full_prose)
        if not m:
            continue
        win_start = max(0, m.start() - 35)
        win_end = min(len(full_prose), m.end() + 55)
        window = full_prose[win_start:win_end]
        if not PLAIN_EXPLAIN_CUE_RX.search(window):
            print(
                f"WARN: UNEXPLAINED_TERM 检测到专业术语 {label} 但未在首次出现处或 term_notes 中找到大白话解释；"
                "请补一句人话说明它是什么、用来回答什么问题，别让读者自己去查",
                file=sys.stderr,
            )


def _render_how_to_read_box(
    how_to_read: str,
    raw_terms: Any,
    pcode: str,
    sid: str,
    has_image: bool,
    allow_missing_bio: bool,
    leak_check_pool: list[tuple[str, str]],
    explained_terms: set[str],
) -> tuple[str, str, list[dict[str, str]]]:
    """师兄带读区（怎么看这张图 + 陌生名词大白话速查），默认常显、永不折叠隐藏。"""
    guide = (how_to_read or "").strip()
    term_rows: list[str] = []
    pub_terms: list[dict[str, str]] = []
    if isinstance(raw_terms, list):
        for idx, item in enumerate(raw_terms):
            if not isinstance(item, dict):
                continue
            term = str(item.get("term") or item.get("name") or "").strip()
            plain = str(item.get("plain") or item.get("explain") or item.get("meaning") or "").strip()
            if not term or not plain:
                continue
            leak_check_pool.append((f"step:{sid}:term_notes[{idx}].term", term))
            leak_check_pool.append((f"step:{sid}:term_notes[{idx}].plain", plain))
            explained_terms.add(f"{term} {plain}")
            pub_terms.append({"term": term, "plain": plain})
            term_rows.append(
                '<div class="rv-term-item">'
                f'<span class="rv-term-name">{html.escape(term)}</span>'
                f'<span class="rv-term-plain">{render_inline_md(plain)}</span></div>'
            )

    if guide:
        leak_check_pool.append((f"step:{sid}:how_to_read", guide))
    elif has_image and not allow_missing_bio:
        print(
            f"WARN: MISSING_HOW_TO_READ: {pcode} ({sid}) 缺少「怎么看这张图」（how_to_read）；"
            "请像师兄师姐带看图一样，用大白话写清横纵轴/颜色代表什么、目光先看哪里，以及陌生概念的含义",
            file=sys.stderr,
        )

    if not guide and not term_rows:
        return "", "", pub_terms

    body_html = ""
    if guide:
        lead, items = _split_numbered_items(guide)
        if len(items) >= 2:
            lead_p = f"<p>{render_inline_md(lead)}</p>" if lead else ""
            body_html = f'<div class="rv-guide-body">{lead_p}{_render_scan_list(items)}</div>'
        else:
            body_html = f'<div class="rv-guide-body">{render_paragraphs(guide)}</div>'

    terms_html = f'<div class="rv-term-list" aria-label="名词解释">{"".join(term_rows)}</div>' if term_rows else ""
    box_html = (
        '<div class="rv-guide-box" data-guide-mode="mentor">'
        '<div class="rv-guide-head">怎么看这张图</div>'
        f'{body_html}{terms_html}</div>'
    )
    return box_html, guide, pub_terms


def _render_scan_list(items: list[str]) -> str:
    lis = "".join(f"<li>{render_inline_md(it)}</li>" for it in items if it.strip())
    return f'<ul class="rv-scan-list">{lis}</ul>' if lis else ""


def _render_key_metrics_strip(
    raw_metrics: Any,
    sid: str,
    leak_check_pool: list[tuple[str, str]],
) -> tuple[str, list[dict[str, str]]]:
    """渲染紧凑关键指标条（把高密度数字从散文中剥离为 tabular-nums 结构化卡片）。"""
    if not isinstance(raw_metrics, list) or not raw_metrics:
        return "", []
    cells: list[str] = []
    pub_metrics: list[dict[str, str]] = []
    for idx, item in enumerate(raw_metrics):
        label = ""
        value = ""
        note = ""
        if isinstance(item, dict):
            label = str(item.get("label") or item.get("name") or "").strip()
            value = str(item.get("value") or item.get("val") or "").strip()
            note = str(item.get("note") or item.get("sub") or "").strip()
        elif isinstance(item, str) and (":" in item or "：" in item):
            sep = "：" if "：" in item else ":"
            k, v = item.split(sep, 1)
            label, value = k.strip(), v.strip()
        if not label or not value:
            continue
        leak_check_pool.append((f"step:{sid}:key_metrics[{idx}]:label", label))
        leak_check_pool.append((f"step:{sid}:key_metrics[{idx}]:value", value))
        if note:
            leak_check_pool.append((f"step:{sid}:key_metrics[{idx}]:note", note))
        pub_metrics.append({"label": label, "value": value, **({"note": note} if note else {})})
        note_html = f'<span class="rv-kv-note">{html.escape(note)}</span>' if note else ""
        cells.append(
            '<div class="rv-kv-cell">'
            f'<span class="rv-kv-label">{html.escape(label)}</span>'
            f'<span class="rv-kv-val">{html.escape(value)}</span>'
            f'{note_html}</div>'
        )
    if not cells:
        return "", []
    return f'<div class="rv-kv-strip" aria-label="关键量化指标">{"".join(cells)}</div>', pub_metrics


def _render_scannable_evidence(
    text: str,
    label: str,
    drawer_title: str,
    inline_limit: int = 150,
    extra_drawer_cls: str = "",
) -> str:
    """渐进式披露（Progressive Disclosure）：短结论直出，高密度多条数值自动切条并折进按需抽屉。"""
    s = (text or "").strip()
    if not s:
        return ""
    lead, items = _split_numbered_items(s)
    if len(items) >= 2:
        lead_html = (
            f'<p class="rv-ev-lead"><strong>{html.escape(label)}：</strong>{render_inline_md(lead)}</p>'
            if lead
            else f'<p class="rv-ev-lead"><strong>{html.escape(label)}：</strong>{render_inline_md(items[0])}</p>'
        )
        summary_txt = f"{drawer_title}（共 {len(items)} 条）"
        cls_attr = f"rv-detail-drawer {extra_drawer_cls}".strip()
        return (
            f'<div class="rv-evidence-block">{lead_html}'
            f'<details class="{cls_attr}"><summary>{html.escape(summary_txt)}</summary>'
            f'<div class="rv-detail-body">{_render_scan_list(items)}</div></details></div>'
        )
    if len(s) > inline_limit:
        short_lead, rem = _extract_lead_sentence(s, max_len=105)
        if rem:
            clauses = [c.strip().rstrip("；;") for c in re.split(r"[；;\n]+", rem) if c.strip()]
            detail_inner = _render_scan_list(clauses) if len(clauses) >= 2 else f"<p>{render_inline_md(rem)}</p>"
            cls_attr = f"rv-detail-drawer {extra_drawer_cls}".strip()
            return (
                f'<div class="rv-evidence-block">'
                f'<p class="rv-ev-lead"><strong>{html.escape(label)}：</strong>{render_inline_md(short_lead)}</p>'
                f'<details class="{cls_attr}"><summary>{html.escape(drawer_title)}</summary>'
                f'<div class="rv-detail-body">{detail_inner}</div></details></div>'
            )
    return f'<p class="wt-field"><strong>{html.escape(label)}：</strong>{render_inline_md(s)}</p>'


def _render_caution_block(caution: str, label: str = "局限与注意") -> str:
    """边界说明渐进式披露：简短边界单行轻提示，多条详述自动分条折进平静抽屉避免防御文字墙。"""
    s = re.sub(r"^(?:边界披露|结果局限|证据边界)\s*[：:]\s*", "", (caution or "").strip())
    if not s:
        return ""
    lead, items = _split_numbered_items(s)
    if len(items) >= 2:
        preview = items[0] if len(items[0]) <= 34 else items[0][:32].rstrip("，,；; ") + "…"
        lead_p = f'<p class="rv-detail-lead">{render_inline_md(lead)}</p>' if lead else ""
        return (
            f'<details class="rv-detail-drawer rv-detail-caution">'
            f'<summary>{html.escape(label)}（共 {len(items)} 条：{html.escape(preview)}）</summary>'
            f'<div class="rv-detail-body">{lead_p}{_render_scan_list(items)}</div></details>'
        )
    if len(s) > 75:
        preview = s[:36].rstrip("，,；; ") + "…"
        clauses = [c.strip().rstrip("；;") for c in re.split(r"[；;\n]+", s) if c.strip()]
        inner = _render_scan_list(clauses) if len(clauses) >= 2 else f"<p>{render_inline_md(s)}</p>"
        return (
            f'<details class="rv-detail-drawer rv-detail-caution">'
            f'<summary>{html.escape(label)}：{html.escape(preview)}</summary>'
            f'<div class="rv-detail-body">{inner}</div></details>'
        )
    return f'<p class="rv-caution-inline"><strong>{html.escape(label)}：</strong>{render_inline_md(s)}</p>'


def _render_overview_banner(
    ov: dict[str, Any],
    step_count: int,
    ms_count: int,
    process_count: int,
    ref_count: int,
    leak_check_pool: list[tuple[str, str]],
) -> str:
    """结构化总览横幅：禁止长段整块加粗，采用倒金字塔导语 + 按需背景抽屉 + 双列路线清单。"""
    summary = str(ov.get("summary", "")).strip()
    if not summary:
        return ""
    leak_check_pool.append(("ui:overview:summary", summary))
    if len(summary) > 120:
        print(
            f"WARN: ui.overview.summary 长度为 {len(summary)} 字（建议 <= 80 字一句话导语，其余已自动折叠至背景抽屉）",
            file=sys.stderr,
        )
    lead_title, extra_bg = _extract_lead_sentence(summary, max_len=95)
    bg_drawer = ""
    if extra_bg:
        clauses = [c.strip().rstrip("；;") for c in re.split(r"[；;\n]+", extra_bg) if c.strip()]
        bg_inner = _render_scan_list(clauses) if len(clauses) >= 2 else f"<p>{render_inline_md(extra_bg)}</p>"
        bg_drawer = (
            '<details class="rv-detail-drawer wt-overview-more">'
            '<summary>背景说明</summary>'
            f'<div class="rv-detail-body">{bg_inner}</div></details>'
        )

    ov_items_raw = ov.get("items") or []
    rows_html: list[str] = []
    for i, x in enumerate(ov_items_raw):
        item_s = str(x).strip()
        if not item_s:
            continue
        leak_check_pool.append((f"ui:overview:item_{i}", item_s))
        m_sep = re.match(r"^([^：:\n]{2,42})[：:]\s*(.+)$", item_s)
        if m_sep:
            rows_html.append(
                '<div class="wt-ov-row">'
                f'<span class="wt-ov-label">{html.escape(m_sep.group(1).strip())}</span>'
                f'<span class="wt-ov-desc">{render_inline_md(m_sep.group(2).strip())}</span></div>'
            )
        else:
            rows_html.append(
                f'<div class="wt-ov-row wt-ov-row-plain"><span class="wt-ov-desc">{render_inline_md(item_s)}</span></div>'
            )
    list_html = f'<div class="wt-overview-list">{"".join(rows_html)}</div>' if rows_html else ""

    ref_range = f"参考1–参考{ref_count}" if ref_count > 1 else ("参考1" if ref_count == 1 else "无文献图")
    plot_range = f"图1–图{step_count}" if step_count > 1 else "图1"
    legend_html = (
        f'<div class="wt-overview-legend">'
        f'<span><span class="rv-code-badge rv-code-p">{plot_range}</span> 全部图卡（{step_count}）</span>'
        f'<span><span class="rv-ms-badge">正图 × {ms_count}</span></span>'
        f'<span><span class="rv-role-badge rv-role-process">过程图 × {process_count}</span></span>'
        f'<span><span class="rv-code-badge rv-code-r">{ref_range}</span> 文献原图</span>'
        f'</div>'
    )
    return (
        '<div class="wt-overview-banner">'
        f'<div class="wt-overview-title">{html.escape(lead_title)}</div>'
        f'{bg_drawer}{list_html}{legend_html}</div>'
    )


def _render_and_validate_bio_meaning(
    raw_bio: Any,
    pcode: str,
    sid: str,
    observation: str,
    ppt_takeaway: str,
    allow_missing_bio: bool,
    leak_check_pool: list[tuple[str, str]],
    bio_errors: list[str],
) -> tuple[str, Any]:
    """通用 2+1 科学论证模型（Toulmin CER / eLife Assessment）：核心意义 + 主线作用（必填）+ 可选排除假设。"""
    def _norm_cmp(s: str) -> str:
        return re.sub(r"[\s，,。.;；:：!！?？]+", "", s)

    if isinstance(raw_bio, dict):
        has_universal_key = any(str(raw_bio.get(k) or "").strip() for k in ("meaning", "significance", "takeaway"))
        meaning = str(
            raw_bio.get("meaning")
            or raw_bio.get("significance")
            or raw_bio.get("takeaway")
            or raw_bio.get("mechanism")
            or raw_bio.get("biology")
            or ""
        ).strip()
        custom_label = str(raw_bio.get("meaning_label") or "").strip()
        if custom_label:
            meaning_tag = custom_label[:10]
        elif not has_universal_key and str(raw_bio.get("mechanism") or raw_bio.get("biology") or "").strip():
            meaning_tag = "生物学机制"
        else:
            meaning_tag = "核心意义"
        rules_out = str(raw_bio.get("rules_out") or raw_bio.get("excludes") or "").strip()
        rules_tag = str(raw_bio.get("rules_out_label") or "排除干扰").strip()[:10] or "排除干扰"
        role = str(raw_bio.get("mainline_role") or raw_bio.get("story_role") or "").strip()

        if not meaning and not role and not rules_out:
            if not allow_missing_bio:
                bio_errors.append(
                    f"MISSING_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning 为空（请填写 meaning「核心意义」与 mainline_role「主线作用」）"
                )
            return "", ""
        if not allow_missing_bio:
            if len(meaning) < 15:
                bio_errors.append(
                    f"INCOMPLETE_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning.meaning 缺失或过短（{len(meaning)} 字，需 >= 15 字用人话写清核心科学判断或结论意义）"
                )
            if len(role) < 15:
                bio_errors.append(
                    f"INCOMPLETE_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning.mainline_role 缺失或过短（{len(role)} 字，需 >= 15 字写清承接哪张图、推进哪一步或删掉会断在哪）"
                )
            if rules_out and len(rules_out) < 8:
                bio_errors.append(
                    f"INCOMPLETE_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning.rules_out 过短（{len(rules_out)} 字，若该图不涉及排除替代假设可直接省略该字段）"
                )
            if meaning and SHALLOW_BIO_MEANING_RX.match(re.sub(r"\s+", "", meaning)):
                bio_errors.append(
                    f"SHALLOW_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning.meaning 仅复述图表形式而非科学判断 -> {meaning!r}"
                )
            if meaning and observation and _norm_cmp(meaning) == _norm_cmp(observation):
                bio_errors.append(
                    f"SHALLOW_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning.meaning 与 observation 逐字重复，请提炼科学意义而非照抄数据现象"
                )
        rows_html: list[str] = []
        pub_obj: dict[str, str] = {}
        for tag, key_name, val in [
            (meaning_tag, "meaning", meaning),
            ("主线作用", "mainline_role", role),
            (rules_tag, "rules_out", rules_out),
        ]:
            if val:
                pub_obj[key_name] = val
                leak_check_pool.append((f"step:{sid}:bio_meaning.{key_name}", val))
                rows_html.append(
                    f'<div class="rv-bio-row" data-bio-part="{key_name}">'
                    f'<span class="rv-bio-tag">{html.escape(tag)}</span>'
                    f'<span class="rv-bio-val">{render_inline_md(val).replace(chr(10), "<br>")}</span></div>'
                )
        if custom_label:
            pub_obj["meaning_label"] = meaning_tag
        if not rows_html:
            return "", ""
        return (
            '<div class="rv-bio-box" data-bio-mode="structured">'
            '<div class="rv-bio-head">核心意义与主线作用</div>'
            f'{"".join(rows_html)}</div>',
            pub_obj,
        )

    bio_str = str(raw_bio or "").strip()
    if not bio_str:
        if not allow_missing_bio:
            bio_errors.append(
                f"MISSING_BIO_MEANING: {pcode} ({sid}) 缺少「核心意义与主线作用」（bio_meaning）；"
                "推荐填对象 {meaning, mainline_role}（可选 rules_out）或 >= 30 字说明科学意义与主线作用"
            )
        return "", ""

    leak_check_pool.append((f"step:{sid}:bio_meaning", bio_str))
    if not allow_missing_bio:
        if len(bio_str) < 30:
            bio_errors.append(
                f"SHALLOW_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning 过短（{len(bio_str)} 字，需 >= 30 字同时讲清核心意义与在主线中的作用）"
            )
        if SHALLOW_BIO_MEANING_RX.match(re.sub(r"\s+", "", bio_str)):
            bio_errors.append(
                f"SHALLOW_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning 仅复述图表形式而非科学判断与主线作用 -> {bio_str!r}"
            )
        if observation and _norm_cmp(bio_str) == _norm_cmp(observation):
            bio_errors.append(
                f"SHALLOW_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning 与数据现象（observation）逐字重复，请写清核心意义与主线作用"
            )
        if ppt_takeaway and _norm_cmp(bio_str) == _norm_cmp(ppt_takeaway):
            bio_errors.append(
                f"SHALLOW_BIO_MEANING: {pcode} ({sid}) 的 bio_meaning 照搬了一句话图片意义，请展开核心判断与承上启下的主线作用"
            )
    return (
        '<div class="rv-bio-box" data-bio-mode="text">'
        '<div class="rv-bio-head">核心意义与主线作用</div>'
        f'<p>{render_inline_md(bio_str).replace(chr(10), "<br>")}</p></div>',
        bio_str,
    )


def build_html(
    cfg: dict[str, Any],
    base_dir: Path,
    compress_max_w: int | None = None,
    quality: int = 72,
    allow_leaks: bool = False,
    shell: str = "auto",
    am_script: Path | None = None,
    allow_all_manuscript: bool = False,
    allow_missing_bio: bool = False,
) -> tuple[str, dict[str, Any]]:
    ui = cfg.get("ui") or {}
    refs_list = cfg.get("references") or []
    nodes_list = cfg.get("nodes") or []
    panels_list = cfg.get("panels") or []
    groups_list = cfg.get("paper_groups") or []

    if not nodes_list and not panels_list:
        raise ValueError("workbench.json 至少需要包含 1 个逻辑节点（nodes）或 1 个论文面板（panels）")

    # 1) 索引核心参考文献完整原图 -> panel-R1..RN，并分配中文简短编号 参考1..参考m
    ref_map: dict[str, dict[str, Any]] = {}
    ref_public: dict[str, dict[str, str]] = {}
    ref_pool_html: list[str] = []
    leak_check_pool: list[tuple[str, str]] = []
    used_ref_codes: set[str] = set()
    auto_r_idx = 1

    for idx, ref in enumerate(refs_list, 1):
        rk = ref["key"]
        rpid = f"panel-R{idx}"
        explicit_rc = str(ref.get("code") or ref.get("ref_code") or "").strip()
        if explicit_rc:
            if explicit_rc in used_ref_codes:
                raise ValueError(f"文献编号重复: {explicit_rc!r}")
            rcode = explicit_rc
        else:
            while f"参考{auto_r_idx}" in used_ref_codes:
                auto_r_idx += 1
            rcode = f"参考{auto_r_idx}"
            auto_r_idx += 1
        used_ref_codes.add(rcode)

        img_path = (base_dir / ref["image"]).resolve()
        uri, w, h = encode_image_data_uri(img_path, compress_max_w, quality)
        doi = str(ref.get("doi", "")).strip()
        doi_link = ""
        if doi:
            if not re.fullmatch(r"10\.\d{4,9}/[A-Za-z0-9._;()/:-]+", doi):
                raise ValueError(f"无效的文献 DOI: {doi!r}")
            doi_link = f' <a href="https://doi.org/{html.escape(doi)}" target="_blank" rel="noopener noreferrer">查看原文</a>'
        meta_line = f"{html.escape(str(ref.get('article_title', '')))} · {html.escape(str(ref.get('journal', '')))}, {html.escape(str(ref.get('year', '')))}{doi_link}"
        cap_zh = str(ref.get("caption_zh", "")).strip()
        leak_check_pool.append((f"reference:{rk}:caption_zh", cap_zh))
        cap_drawer = (
            f'<details class="review-zh-caption"><summary>中文图注</summary>'
            f'<div class="review-zh-caption-text">{html.escape(cap_zh)}</div></details>'
            if cap_zh
            else ""
        )
        ref_pool_html.append(
            f'<section class="am-panel" id="{rpid}" data-ref-code="{html.escape(rcode)}">'
            f'<div class="am-panel-head">'
            f'<span class="rv-code-badge rv-code-r" data-ref-code="{html.escape(rcode)}">{html.escape(rcode)}</span>'
            f'<h2>{html.escape(ref["label"])}</h2></div>'
            f'<div class="am-panel-body">'
            f'<p class="review-reference-source">{meta_line}</p>'
            f'<figure class="am-figure"><img src="{uri}" width="{w}" height="{h}" alt="{html.escape(rcode + " · " + ref["label"])}"></figure>'
            f'{cap_drawer}</div></section>'
        )
        ref_map[rk] = {**ref, "panel_id": rpid, "code": rcode}
        ref_public[rk] = {"panel_id": rpid, "code": rcode, "label": ref["label"]}

    def sanitize_matches(matches: list[dict[str, Any]] | None, owner: str) -> list[dict[str, str]]:
        out = []
        for m in matches or []:
            rk = m.get("ref_key", "")
            if rk not in ref_map:
                raise ValueError(f"{owner} 引用了未定义的 ref_key: {rk!r}")
            rcode = ref_map[rk]["code"]
            tp = str(m.get("target_panel", "")).strip()
            out.append({
                "ref_key": rk,
                "ref_code": rcode,
                "target_panel": tp,
                "ref_panel_code": format_ref_panel_code(rcode, tp),
                "focus": str(m.get("focus", "")).strip(),
                "reason": str(m.get("reason", "")).strip(),
            })
        return out

    # 2) 构建单一连续流（合并 nodes + panels）
    unified_nodes = _normalize_unified_nodes(nodes_list, panels_list, groups_list)

    nav_groups: list[str] = ['<span class="review-nav-label">章节</span>']
    stream_cards: list[str] = []
    public_modules: list[dict[str, Any]] = []
    ms_jump_items: list[dict[str, str]] = []
    used_plot_codes: set[str] = set()
    auto_p_idx = 1
    step_count = 0
    bio_errors: list[str] = []
    explained_terms: set[str] = set()

    for nd in unified_nodes:
        mid = nd["node_id"]
        nd_steps = nd.get("steps") or []
        if not nd_steps:
            continue
        nd_status = str(nd.get("status", "draft")).lower()
        nd_status_pill = (
            '<span class="rv-status-pill rv-status-locked">已确认</span>'
            if nd_status == "locked"
            else '<span class="rv-status-pill rv-status-draft">待确认</span>'
        )
        btns = [
            f'<button type="button" data-wt-module="{html.escape(mid)}" data-wt-target="{html.escape(nd_steps[0]["step_id"])}">{html.escape(nd["nav_label"])}</button>'
        ]
        nd_has_ms = any(resolve_card_role(st)[1] for st in nd_steps)
        bio_thesis = str(nd.get("bio_thesis") or nd.get("node_guide") or "").strip()
        if bio_thesis:
            leak_check_pool.append((f"node:{mid}:bio_thesis", bio_thesis))
        thesis_html = (
            f'<div class="wt-node-thesis"><span class="wt-node-thesis-tag">本节带读</span>'
            f'<p>{render_inline_md(bio_thesis)}</p></div>'
            if bio_thesis
            else ""
        )
        stream_cards.append(
            f'<div class="wt-module-banner" data-has-ms="{"true" if nd_has_ms else "false"}">'
            f'<h3>{html.escape(nd["title"])}{nd_status_pill}</h3>{thesis_html}</div>'
        )
        pub_steps: list[dict[str, Any]] = []

        for st in nd_steps:
            step_count += 1
            sid = st["step_id"]
            sno = str(st.get("step_no") or f"图{step_count}")
            st_title = str(st.get("title", "")).strip()
            if len(st_title) > 20:
                print(
                    f"WARN: {sid} 标题长度为 {len(st_title)} 字，建议压缩至 15 字内直说核心结论（避免塞入软件名或内部筛选前缀）",
                    file=sys.stderr,
                )
            explicit_pc = str(st.get("code") or st.get("plot_code") or "").strip()
            if explicit_pc:
                if explicit_pc in used_plot_codes:
                    raise ValueError(f"左栏图卡编号重复: {explicit_pc!r}")
                pcode = explicit_pc
            else:
                while f"图{auto_p_idx}" in used_plot_codes:
                    auto_p_idx += 1
                pcode = f"图{auto_p_idx}"
                auto_p_idx += 1
            used_plot_codes.add(pcode)

            role, is_ms, kind = resolve_card_role(st)
            fig_id = str(st.get("figure_id", "")).strip()
            st_status = str(st.get("status", nd_status)).lower()

            ms_attr = ' data-manuscript-fig="true"' if is_ms else ""
            btns.append(
                f'<button type="button" data-wt-target="{html.escape(sid)}" data-plot-code="{html.escape(pcode)}" data-card-role="{html.escape(role)}"{ms_attr}>{html.escape(pcode)}</button>'
            )

            primary_m = sanitize_matches(st.get("matches"), f"step:{sid}")
            secondary_m = sanitize_matches(st.get("_raw_matches_secondary"), f"step:{sid}:linked")
            final_matches = _merge_matches(primary_m, secondary_m) if secondary_m else primary_m

            # 组装极简 PPT 汇报一句话（图片内容 + 图片意义，用于直接贴在 PPT panel 上下）
            ppt_content = str(st.get("ppt_content") or st.get("panel_content") or "").strip()
            ppt_takeaway = str(st.get("ppt_takeaway") or st.get("panel_meaning") or st.get("ppt_meaning") or "").strip()
            ppt_lines: list[str] = []
            for p_lbl, p_key, p_val in [
                ("图片内容", "ppt_content", ppt_content),
                ("图片意义", "ppt_takeaway", ppt_takeaway),
            ]:
                if p_val:
                    leak_check_pool.append((f"step:{sid}:{p_key}", p_val))
                    compact_val = re.sub(r"\s+", " ", p_val).strip()
                    if len(compact_val) > 60:
                        print(
                            f"WARN: {pcode} ({sid}) 的 {p_lbl} 长度 {len(compact_val)} 字，建议压缩至 15–35 字的一句话以便 PPT 汇报直接引用",
                            file=sys.stderr,
                        )
                    ppt_lines.append(
                        f'<p class="rv-ppt-line" data-ppt-field="{p_key}">'
                        f'<span class="rv-ppt-tag">{p_lbl}</span>'
                        f'<span class="rv-ppt-text">{render_inline_md(compact_val)}</span></p>'
                    )
            ppt_brief_html = (
                f'<div class="rv-ppt-brief" aria-label="PPT 汇报一句话速览">{"".join(ppt_lines)}</div>'
                if ppt_lines
                else ""
            )

            # 组装卡片主体内容（三层渐进式披露：第1层 图件优先 + 核心意义与主线作用 + 可选关键指标；第2层 分析目的/引出下文脉络 + 核心发现导语；第3层 数据明细/局限/初版/方法折叠抽屉）
            body_parts: list[str] = []
            what_check = str(st.get("what_to_check", "")).strip()
            obs_text = str(st.get("observation", "")).strip()
            next_link = str(st.get("next_link", "")).strip()
            how_to_read_raw = str(st.get("how_to_read") or st.get("guide") or "").strip()
            reading = str(st.get("reading", "")).strip()
            effective_how_to_read = how_to_read_raw or reading
            reading_consumed = (not how_to_read_raw) and bool(reading)

            if what_check:
                leak_check_pool.append((f"step:{sid}:what_to_check", what_check))
                body_parts.append(
                    '<div class="rv-lead-why">'
                    '<span class="rv-why-tag">分析目的</span>'
                    f'<p class="rv-why-val">{render_inline_md(what_check)}</p></div>'
                )
            if obs_text:
                leak_check_pool.append((f"step:{sid}:observation", obs_text))
                if len(obs_text) > 260 and not st.get("key_metrics"):
                    print(
                        f"WARN: {pcode} ({sid}) 的 observation 长度 {len(obs_text)} 字（已自动折叠详述，建议把高频数字拆进 key_metrics 卡片）",
                        file=sys.stderr,
                    )
            if next_link:
                leak_check_pool.append((f"step:{sid}:next_link", next_link))

            has_img = bool(st.get("image"))
            if has_img:
                uri, w, h = encode_image_data_uri((base_dir / st["image"]).resolve(), compress_max_w, quality)
                fnote = str(st.get("figure_note", "")).strip()
                leak_check_pool.append((f"step:{sid}:figure_note", fnote))
                cap_html = f"<figcaption>{html.escape(fnote)}</figcaption>" if fnote else ""
                alt_txt = f"{pcode} {fig_id} {st['title']}" if fig_id else f"{pcode} {st['title']}"
                body_parts.append(
                    f'<figure class="am-figure"><img src="{uri}" width="{w}" height="{h}" alt="{html.escape(alt_txt)}">{cap_html}</figure>'
                )

            guide_box_html, pub_how_to_read, pub_term_notes = _render_how_to_read_box(
                effective_how_to_read,
                st.get("term_notes"),
                pcode=pcode,
                sid=sid,
                has_image=has_img,
                allow_missing_bio=allow_missing_bio,
                leak_check_pool=leak_check_pool,
                explained_terms=explained_terms,
            )
            if guide_box_html:
                body_parts.append(guide_box_html)

            bio_box_html, bio_meaning = _render_and_validate_bio_meaning(
                st.get("bio_meaning"),
                pcode=pcode,
                sid=sid,
                observation=obs_text,
                ppt_takeaway=ppt_takeaway,
                allow_missing_bio=allow_missing_bio,
                leak_check_pool=leak_check_pool,
                bio_errors=bio_errors,
            )
            if bio_box_html:
                body_parts.append(bio_box_html)

            kv_strip_html, pub_metrics = _render_key_metrics_strip(st.get("key_metrics"), sid, leak_check_pool)
            if kv_strip_html:
                body_parts.append(kv_strip_html)

            if obs_text:
                body_parts.append(_render_scannable_evidence(obs_text, "核心发现", "详细数据", inline_limit=200))

            caution = str(st.get("caution", "")).strip()
            if reading and not reading_consumed:
                leak_check_pool.append((f"step:{sid}:reading", reading))
                body_parts.append(render_paragraphs(reading))

            if next_link:
                body_parts.append(
                    '<div class="rv-flow-strip">'
                    '<div class="rv-flow-row">'
                    '<span class="rv-flow-tag">下一步</span>'
                    f'<p class="rv-flow-val">{render_inline_md(next_link)}</p></div></div>'
                )
            if caution:
                leak_check_pool.append((f"step:{sid}:caution", caution))
                body_parts.append(_render_caution_block(caution, label="局限与注意"))

            draft_code = ""
            if st.get("draft_image"):
                draft_code = f"{pcode}初版"
                d_uri, d_w, d_h = encode_image_data_uri((base_dir / st["draft_image"]).resolve(), compress_max_w, quality)
                d_note = str(st.get("draft_figure_note", "")).strip()
                leak_check_pool.append((f"step:{sid}:draft_figure_note", d_note))
                d_cap = f"<figcaption>{html.escape(d_note)}</figcaption>" if d_note else ""
                body_parts.append(
                    f'<details class="source-drawer"><summary>'
                    f'<span class="rv-code-badge rv-code-p-pre" data-plot-code="{html.escape(draft_code)}">{html.escape(draft_code)}</span>'
                    f'初版图</summary>'
                    f'<div class="source-drawer-body"><figure class="am-figure">'
                    f'<img src="{d_uri}" width="{d_w}" height="{d_h}" alt="{html.escape(draft_code + " 初版图")}">{d_cap}'
                    f'</figure></div></details>'
                )

            mnote = str(st.get("method_note") or st.get("analysis_methods") or "").strip()
            leak_check_pool.append((f"step:{sid}:method_note", mnote))
            if mnote:
                m_lead, m_items = _split_numbered_items(mnote)
                if len(m_items) >= 2:
                    m_inner = (f"<p>{render_inline_md(m_lead)}</p>" if m_lead else "") + _render_scan_list(m_items)
                else:
                    m_inner = html.escape(mnote)
                body_parts.append(
                    f'<details class="source-drawer"><summary>分析方法</summary>'
                    f'<div class="source-drawer-body">{m_inner}</div></details>'
                )

            # 正图与过程图：统一显式角色标记（card_role）+ 左栏图号徽章 + 对应参考图徽章
            card_classes = ["am-panel", "wt-step-card"]
            card_attrs = [
                f'id="{html.escape(sid)}"',
                f'data-plot-code="{html.escape(pcode)}"',
                f'data-card-role="{html.escape(role)}"',
            ]
            role_badge_html = ""
            if is_ms:
                card_classes.append("is-manuscript-fig")
                card_attrs.append('data-manuscript-fig="true"')
                if fig_id:
                    card_attrs.append(f'data-figure-id="{html.escape(fig_id)}"')
                badge_cls = "rv-ms-badge rv-ms-badge-wetlab" if kind == "wetlab" else "rv-ms-badge"
                badge_prefix = "待补实验" if kind == "wetlab" else "正图"
                badge_text = f"{badge_prefix} {fig_id}" if fig_id else badge_prefix
                role_badge_html = f'<span class="{badge_cls}" aria-label="{html.escape(badge_text)}">{html.escape(badge_text)}</span>'
                ms_jump_items.append({
                    "step_id": sid,
                    "plot_code": pcode,
                    "figure_id": fig_id or pcode,
                    "title": st["title"],
                })
            elif role == "gap_bridge":
                role_badge_html = '<span class="rv-role-badge rv-role-bridge" aria-label="补充证据">补充证据</span>'
            else:
                role_badge_html = '<span class="rv-role-badge rv-role-process" aria-label="过程图">过程图</span>'
            if kind in ("wetlab", "gap_bridge"):
                card_attrs.append(f'data-card-kind="{html.escape(kind)}"')

            xref_html = ""
            if final_matches:
                rcodes = [m["ref_panel_code"] for m in final_matches]
                xref_html = f'<span class="rv-xref-badge" data-ref-codes="{html.escape(",".join(rcodes))}">对应 {html.escape(" / ".join(rcodes))}</span>'

            chapter_txt = str(st.get("tutorial_chapter", "")).strip()
            chapter_html = f'<span class="wt-chapter-badge">{html.escape(chapter_txt)}</span>' if chapter_txt else ""
            card_status_html = (
                '<span class="rv-status-pill rv-status-draft">待确认</span>'
                if st_status == "draft" and nd_status != "draft"
                else ""
            )

            stream_cards.append(
                f'<section class="{" ".join(card_classes)}" {" ".join(card_attrs)}>'
                f'<div class="am-panel-head">'
                f'<span class="rv-code-badge rv-code-p" data-plot-code="{html.escape(pcode)}">{html.escape(pcode)}</span>'
                f'{chapter_html}'
                f'{role_badge_html}'
                f'{xref_html}'
                f'{card_status_html}'
                f'<h2>{html.escape(st["title"])}</h2>'
                f'</div>'
                f'<div class="am-panel-body">{ppt_brief_html}<div class="am-md">{"".join(body_parts)}</div></div>'
                f'</section>'
            )

            pub_step: dict[str, Any] = {
                "step_id": sid,
                "code": pcode,
                "step_no": sno,
                "title": st["title"],
                "tutorial_chapter": chapter_txt,
                "tutorial_step_idx": int(st.get("tutorial_step_idx", -1)),
                "card_role": role,
                "is_manuscript_fig": is_ms,
                "figure_id": fig_id,
                "ppt_content": ppt_content,
                "ppt_takeaway": ppt_takeaway,
                "how_to_read": pub_how_to_read,
                "term_notes": pub_term_notes,
                "bio_meaning": bio_meaning,
                "key_metrics": pub_metrics,
                "alias_ids": list(st.get("alias_ids") or []),
                "matches": final_matches,
            }
            if draft_code:
                pub_step["draft_code"] = draft_code
            pub_steps.append(pub_step)

        nav_groups.append(f'<div class="review-nav-group">{"".join(btns)}</div>')
        t_links = []
        for tl in nd.get("tutorial_links") or []:
            url = str(tl.get("url", "")).strip()
            if url and not url.startswith(("https://", "http://")):
                raise ValueError(f"非法的教程链接: {url!r}")
            t_links.append({
                "title": str(tl.get("title", "")).strip(),
                "section": str(tl.get("section", "")).strip(),
                "url": url,
            })
        public_modules.append({
            "module_id": mid,
            "nav_label": nd["nav_label"],
            "title": nd["title"],
            "why_this_tool": str(nd.get("why_this_tool", "")).strip(),
            "tutorial_links": t_links,
            "tutorial_roadmap": [str(x) for x in (nd.get("tutorial_roadmap") or [])],
            "community_tip": str(nd.get("community_tip", "")).strip(),
            "workflow_chain": str(nd.get("workflow_chain", "")).strip(),
            "steps": pub_steps,
        })

    # 2b) 防全部误标论文终图硬拦截（防止把过程辅图全部标成终图）
    process_count = step_count - len(ms_jump_items)
    if step_count >= 4 and len(ms_jump_items) == step_count and not allow_all_manuscript:
        raise ValueError(
            f"检测到全部 {step_count} 张图卡均被标记为论文终图（过程辅图为 0），疑似漏分论文终图与筛选过程辅图。"
            "请为每步显式设置 card_role（\"manuscript\" 或 \"process\"）；"
            "若本次确属纯终图合集，请显式传入 --allow-all-manuscript。"
        )

    # 2c) 生物学意义与主线作用默认硬门禁（除非显式 --allow-missing-bio）
    if bio_errors:
        raise ValueError("生物学意义与主线作用门禁未通过：\n  - " + "\n  - ".join(bio_errors))

    # 2d) 翻译腔与 AI 味面板文案检查提醒
    smell_pool: list[tuple[str, str]] = [
        ("ui:title", str(ui.get("title", "")).strip()),
        ("ui:subtitle", str(ui.get("subtitle", "")).strip()),
    ]
    sub_txt = str(ui.get("subtitle", "")).strip()
    if sub_txt and (len(sub_txt) > 36 or "->" in sub_txt):
        print(
            f"WARN: ui.subtitle 偏长或含箭头堆砌（{len(sub_txt)} 字），建议写 20 字左右的日常科研一句话说明",
            file=sys.stderr,
        )
    for nd in unified_nodes:
        smell_pool.append((f"node:{nd['node_id']}:nav_label", str(nd.get("nav_label", "")).strip()))
        smell_pool.append((f"node:{nd['node_id']}:title", str(nd.get("title", "")).strip()))
        for st in nd.get("steps") or []:
            smell_pool.append((f"step:{st['step_id']}:title", str(st.get("title", "")).strip()))
    smell_pool.extend(leak_check_pool)
    _check_ai_copy_smells(smell_pool, explained_terms=explained_terms)

    # 总览横幅（置顶于连续流开头：倒金字塔导语 + 按需折叠背景 + 双列路线表）
    ov = ui.get("overview") or {}
    ov_html = _render_overview_banner(
        ov,
        step_count=step_count,
        ms_count=len(ms_jump_items),
        process_count=process_count,
        ref_count=len(ref_public),
        leak_check_pool=leak_check_pool,
    )

    final_msg = str(ui.get("final_message", "")).strip()
    final_html = f'<p class="review-empty" style="padding:12px 0">{html.escape(final_msg)}</p>' if final_msg else ""

    nav_stream_html = f'<div id="review-nav-stream" class="review-nav-pane">{"".join(nav_groups)}</div>'
    left_stream_html = f'<div id="review-left-stream">{ov_html}{"".join(stream_cards)}{final_html}</div>'

    # 3) 后端词泄露门禁
    check_no_backend_leak(leak_check_pool, allow_leaks=allow_leaks)

    # 4) 组装脱敏 #review-config
    public_cfg: dict[str, Any] = {
        "version": "3.2.3",
        "mode": "unified",
        "stream": {
            "modules": public_modules,
        },
        "references": ref_public,
        "ui": {
            "follow_label": str(ui.get("follow_label", "当前看")),
            "no_match": str(ui.get("no_match", "本课题新增，无对应文献")),
        },
    }
    validate_public_config(public_cfg)
    public_cfg_json = json.dumps(public_cfg, ensure_ascii=False).replace("</", "<\\/")

    # 5) 读取内置 CSS/JS 并按需加载 answer-me-with-html 原生外壳（自动降级到 standalone）
    columns_css = (ASSETS_DIR / "columns.css").read_text(encoding="utf-8")
    columns_js = (ASSETS_DIR / "columns.js").read_text(encoding="utf-8")
    if "</style" in columns_css.lower() or "</script" in columns_js.lower():
        raise ValueError("技能 assets 内含非法闭合标签")

    page_title = str(ui.get("title", "课题审阅页"))
    subtitle = str(ui.get("subtitle", "")).strip()
    subtitle_html = f'<p class="review-subtitle">{html.escape(subtitle)}</p>' if subtitle else ""

    shell_choice = (shell or "auto").strip().lower()
    if shell_choice not in ("auto", "am", "standalone"):
        raise ValueError(f"不支持的外壳模式: {shell_choice!r}（仅支持 auto / am / standalone）")

    active_shell = "standalone"
    base_styles: list[str] = [BASE_THEME_CSS]
    runtime_scripts: list[str] = [STANDALONE_TOOLBAR_JS]
    toolbar_html = (
        '<div class="am-toolbar">'
        '<label class="am-pick"><span>明暗</span>'
        '<select data-am="mode" aria-label="明暗模式">'
        '<option value="auto">跟随系统</option>'
        '<option value="light" selected>亮</option>'
        '<option value="dark">暗</option>'
        '</select></label>'
        '<button type="button" data-am="scale-down" aria-label="缩小字号">A−</button>'
        '<button type="button" data-am="scale-up" aria-label="放大字号">A+</button>'
        '</div>'
    )

    if shell_choice in ("auto", "am"):
        found_am = discover_am_script(am_script)
        if found_am and shutil.which("node"):
            try:
                am_data = load_am_shell(page_title, subtitle, found_am)
                base_styles = am_data["styles"]
                toolbar_html = am_data["toolbar_html"]
                runtime_scripts = am_data["scripts"]
                active_shell = "am"
            except Exception as exc:
                if shell_choice == "am":
                    raise
                print(f"WARN: answer-me-with-html 外壳加载失败，已自动降级为内置纯 Python 外壳：{exc}", file=sys.stderr)
        elif shell_choice == "am":
            raise RuntimeError(
                "已指定 --shell am，但未找到 Node.js 或 answer-me-with-html/scripts/am.mjs（可用 --am-script 或环境变量 AM_MJS 指定）"
            )

    all_scripts = runtime_scripts + [columns_js]
    csp_hashes = [f"'sha256-{sha256_b64(sc)}'" for sc in all_scripts]
    csp_content = (
        "default-src 'none'; "
        f"script-src {' '.join(csp_hashes)}; "
        "style-src 'unsafe-inline'; "
        "img-src data:; font-src data:; media-src data:; "
        "connect-src 'self'; form-action 'none'; base-uri 'none'"
    )

    # 顶栏轻量「正图目录 + 只看正图/查看全部」辅助工具（不拆视图）
    ms_tools_html = ""
    if ms_jump_items:
        jump_btns = "".join(
            f'<button type="button" class="review-ms-jump-item" data-stream-target="{html.escape(it["step_id"])}">'
            f'<span class="rv-code-badge rv-code-p">{html.escape(it["plot_code"])}</span>'
            f'<span class="review-ms-jump-fig">{html.escape(it["figure_id"])}</span>'
            f'<span class="review-ms-jump-title">{html.escape(it["title"])}</span></button>'
            for it in ms_jump_items
        )
        ms_tools_html = (
            '<div id="review-ms-tools" class="review-ms-tools" role="group" aria-label="正图快速定位与筛选">'
            '<details class="review-ms-jump">'
            f'<summary class="review-ms-jump-btn">正图目录（{len(ms_jump_items)}）</summary>'
            f'<div class="review-ms-jump-pop">{jump_btns}</div>'
            '</details>'
            '<button type="button" class="review-ms-focus-btn" data-ms-focus="toggle" aria-pressed="false">只看正图</button>'
            '</div>'
        )

    styles_html = "\n".join(f"<style>{st_css}</style>" for st_css in base_styles + [columns_css])
    scripts_html = "\n".join(f"<script>{sc}</script>" for sc in all_scripts)

    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="blueprint" data-mode="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp_content}">
<title>{html.escape(page_title)}</title>
{styles_html}
</head>
<body>
<div id="review-app" data-view="unified" data-ms-focus="off" data-shell="{active_shell}">
  <header class="review-masthead">
    <div class="review-title-block">
      <h1 class="review-title">{html.escape(page_title)}</h1>
      {subtitle_html}
    </div>
    {ms_tools_html}
    {toolbar_html}
  </header>
  <nav class="review-nav" aria-label="主线节点导航">
    {nav_stream_html}
  </nav>
  <main class="review-columns">
    <section class="review-column">
      <h2 class="review-column-title">{html.escape(str(ui.get("left_title", "课题分析")))}</h2>
      <div id="review-left" class="review-scroll review-left">
        {left_stream_html}
      </div>
    </section>
    <section class="review-column">
      <h2 class="review-column-title">{html.escape(str(ui.get("right_title", "文献与教程")))}</h2>
      <div class="review-right">
        <div class="review-reference-controls">
          <p id="review-follow" class="review-follow">{html.escape(str(ui.get("follow_label", "当前看")))}</p>
          <div id="review-tutorial-card" class="wt-tutorial-card" data-mode="full" hidden>
            <div class="wt-tutorial-card-head">
              <span class="wt-tutorial-card-kicker">参考教程</span>
              <span class="wt-tutorial-card-chapter"></span>
              <span class="wt-tutorial-card-toolkit" hidden></span>
              <button type="button" class="wt-tutorial-jump-btn" hidden>回到该图</button>
            </div>
            <div class="wt-tutorial-card-title"></div>
            <div class="wt-tutorial-card-why"></div>
            <div class="wt-tutorial-card-roadmap"></div>
            <div class="wt-tutorial-card-links"></div>
            <div class="wt-tutorial-card-chain"></div>
            <div class="wt-tutorial-card-tip"></div>
          </div>
          <div id="review-ref-divider" class="review-ref-divider"><span>文献原图</span></div>
          <div id="review-reference-tabs" class="review-reference-tabs"></div>
          <p id="review-reference-focus" class="review-reference-focus"></p>
        </div>
        <div id="review-reference-scroll" class="review-scroll review-reference-scroll">
          <div id="review-empty" class="review-empty" hidden>{html.escape(str(ui.get("no_match", "本课题新增，无对应文献")))}</div>
        </div>
      </div>
    </section>
  </main>
  <div id="review-pool" hidden>{"".join(ref_pool_html)}</div>
  <dialog id="review-zoom" class="review-zoom">
    <header><span class="review-zoom-title"></span><button type="button">{html.escape(str(ui.get("close_label", "关闭")))}</button></header>
    <div class="review-zoom-body"><img alt=""></div>
  </dialog>
</div>
<script id="review-config" type="application/json">{public_cfg_json}</script>
{scripts_html}
</body>
</html>
"""
    stats = {
        "shell": active_shell,
        "nodes": len(public_modules),
        "steps": step_count,
        "manuscript_figs": len(ms_jump_items),
        "process_figs": process_count,
        "references": len(ref_public),
        "bytes": len(full_html.encode("utf-8")),
    }
    return full_html, stats


def scaffold_init(target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "previews").mkdir(exist_ok=True)
    (target_dir / "references").mkdir(exist_ok=True)
    cfg_path = target_dir / "workbench.json"
    if cfg_path.exists():
        raise FileExistsError(f"配置文件已存在，拒绝覆盖: {cfg_path}")
    sample = {
        "ui": {
            "title": "课题审阅页（示例）",
            "subtitle": "按章节串联过程图与正图，右侧同步对照文献原图",
            "left_title": "课题分析",
            "right_title": "文献与教程",
            "follow_label": "当前看",
            "no_match": "本课题新增，无对应文献",
            "close_label": "关闭",
            "overview": {
                "summary": "当前章节进度总览",
                "items": ["第 1 部分（待确认）：替换真实图片后，按 card_role 区分正图（manuscript）与过程图（process）"]
            },
            "final_message": "以上为当前全部内容。"
        },
        "references": [],
        "nodes": [
            {
                "node_id": "M1",
                "nav_label": "第 1 部分：全大类初筛",
                "title": "第 1 部分：从全大类细胞找出目标亚群",
                "status": "draft",
                "bio_thesis": "这一节我们只解决一个最基础的问题：在疾病组织里，所有细胞大类中到底是谁的变化最明显？我们先确认每个阶段都采到了全部常见细胞（避免漏采造成的假象），再把所有细胞大类放在同一标准下排队，找出变化最突出的主角细胞，交给第 2 部分继续拆解。",
                "why_this_tool": "沿用核心参考文献使用的常规分析包，保证排序标准和顶刊论文一致",
                "tutorial_roadmap": ["全大类质量与分布核查", "全大类统一标准排序（入正图）"],
                "tutorial_links": [],
                "workflow_chain": "全大类对象 → 统一层级指标计算 → 确定目标亚群",
                "community_tip": "可对照分析包官方入门教程核查默认参数",
                "steps": [
                    {
                        "step_id": "panel-P1",
                        "code": "图1",
                        "step_no": "步骤 1.1",
                        "title": "所有细胞大类都采齐了，没有样本偏倚",
                        "tutorial_chapter": "教程第 1 节",
                        "tutorial_step_idx": 0,
                        "card_role": "process",
                        "is_manuscript_fig": False,
                        "ppt_content": "不同疾病阶段里，各大类细胞在每个样本中的占比分布",
                        "ppt_takeaway": "每个阶段都稳定测到了全部主要细胞，后面的差异不是漏采造成的",
                        "what_to_check": "正式比较哪种细胞变化最大之前，我们先得排除一个常见坑：会不会某个阶段刚好少采了一类细胞，导致后面算出来的比例虚高？所以这一步先检查所有一级细胞大类在每个阶段里有没有完整测到。",
                        "how_to_read": "横轴从左到右是不同的疾病阶段，纵轴是各大类细胞占总细胞数的比例，不同颜色代表不同的细胞大类。你只需要扫一眼每一根柱子：所有颜色在各个阶段里都稳定出现，没有哪一个阶段整块缺失，说明采样底子是干净的。",
                        "term_notes": [
                            {"term": "一级细胞大类", "plain": "把组织里所有细胞先按最粗的家族分类（比如上皮、成纤维、免疫细胞），避免还没看清全貌就先入为主只盯某一个小亚群。"}
                        ],
                        "observation": "全部主要细胞大类在各个阶段都有稳定覆盖，没有缺失组别，可以放心进入下一步比较。",
                        "key_metrics": [
                            {"label": "覆盖范围", "value": "全一级大类", "note": "无缺失组别"},
                            {"label": "比较前提", "value": "统一分母", "note": "每阶段采样均衡"},
                        ],
                        "bio_meaning": {
                            "meaning_label": "质量基线",
                            "meaning": "各个疾病阶段都稳定测到了全部常见细胞大类，说明后面看到的细胞比例变化来自真实的疾病改变，而不是取样或测序漏检造成的假象。",
                            "mainline_role": "这一步给紧接着的图2兜底；如果没有先做这一步检查，审稿人很容易质疑图2里排第一的细胞只是因为样本没采齐。",
                        },
                        "next_link": "既然确认每个阶段的采样都很均衡，接下来自然要问：在所有这些细胞大类里，到底哪一类在生病后变化最剧烈？请看图2。",
                        "method_note": "在此写面向读者的样本量、统计单位与分母计算方式",
                        "matches": []
                    },
                    {
                        "step_id": "panel-P2",
                        "code": "图2",
                        "step_no": "步骤 1.2",
                        "title": "全大类统一排序，目标细胞群排第一",
                        "tutorial_chapter": "教程第 2 节",
                        "tutorial_step_idx": 1,
                        "card_role": "manuscript",
                        "is_manuscript_fig": True,
                        "figure_id": "Fig. 1A",
                        "ppt_content": "全部细胞大类在疾病进展中的变化幅度排序",
                        "ppt_takeaway": "目标细胞群在所有大类中变化排第一，成为后续重点研究的主角",
                        "what_to_check": "图1已经排除了漏采的问题。现在我们不靠主观猜测，直接把所有细胞大类放在同一把尺子下（同一变化幅度指标）一起排队，看看生病后到底是谁反应最强。",
                        "how_to_read": "纵轴列出了组织里所有的细胞大类，横轴表示疾病组相对正常组的变化幅度，越往右说明变化越大。目光直接看最顶部突出向右的那一根，就是本课题变化最强的核心细胞群，而且它和排在后面的其他细胞拉开了明显距离。",
                        "observation": "目标细胞群排在所有细胞大类的第 1 位，变化方向一致向上，明显高于其余同级细胞大类。",
                        "key_metrics": [
                            {"label": "排序位次", "value": "第 1 / 全大类"},
                            {"label": "变化方向", "value": "持续升高", "note": "明显高于其余大类"},
                        ],
                        "bio_meaning": {
                            "meaning_label": "筛选定位",
                            "meaning": "把全部细胞大类放在同一标准下公平比较后，疾病引起的变化主要集中在目标细胞群，而不是所有细胞一起随机波动。",
                            "rules_out": "因为是所有大类一起参与排序，排除了“研究者一开始就偏心挑热门细胞”的质疑。",
                            "mainline_role": "它顺着图1的采样检查正式找出整篇论文的主角细胞；接下来的第 2 部分，我们就会专门钻进这群细胞里面，看它内部细分出哪些功能亚群、以及是谁在背后驱动它变化。",
                        },
                        "next_link": "现在我们已经找到变化最大的主角细胞群了，下一步要回答两个问题：这群细胞内部是不是都一样？又是谁发信号激活了它？这就是第 2 部分要拆解的内容。",
                        "caution": "这一步只回答了“哪一大类细胞变化最大”，还没有拆开看它内部的细分亚群和上游驱动信号，这些都由第 2 部分来补齐。",
                        "method_note": "在此写面向读者的统计检验与多重检验校正方式",
                        "matches": []
                    }
                ]
            }
        ]
    }
    cfg_path.write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"INITIALIZED: {cfg_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="cherry-pick v3.2 离线审阅工作台 HTML 构建器")
    ap.add_argument("--init", type=Path, help="在指定目录初始化最小 workbench.json 模板")
    ap.add_argument("--config", type=Path, help="workbench.json 路径")
    ap.add_argument("--out", type=Path, help="主版无损离线 HTML 输出路径")
    ap.add_argument("--mirror", type=Path, help="可选：小于 4.8 MiB 的压缩镜像输出路径（需 Pillow）")
    ap.add_argument("--mirror-limit", type=int, default=5_033_164, help="镜像体积上限（字节，默认 4.8 MiB）")
    ap.add_argument(
        "--shell",
        choices=("auto", "am", "standalone"),
        default="auto",
        help="底层外壳模式：auto（默认，有 am.mjs + Node 时自动启用完整评论/标注/回复）| am | standalone",
    )
    ap.add_argument("--am-script", type=Path, help="显式指定 answer-me-with-html 的 am.mjs 路径")
    ap.add_argument(
        "--allow-all-manuscript",
        action="store_true",
        help="允许 4 张以上图卡全部标记为论文终图（仅限纯终图合集使用）",
    )
    ap.add_argument(
        "--allow-missing-bio",
        action="store_true",
        help="仅用于兼容极早期旧配置：跳过「生物学意义与主线作用」(bio_meaning) 默认必填与反浅层复述门禁",
    )
    ap.add_argument("--allow-leaks", action="store_true", help="仅调试用：允许存在疑似后端词警告而不阻断")
    args = ap.parse_args()

    if args.init:
        scaffold_init(args.init)
        return

    if not args.config or not args.out:
        ap.error("请提供 --config 与 --out，或使用 --init 初始化模板")

    cfg_path = args.config.resolve()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    base_dir = cfg_path.parent

    main_html, stats = build_html(
        cfg,
        base_dir,
        allow_leaks=args.allow_leaks,
        shell=args.shell,
        am_script=args.am_script,
        allow_all_manuscript=args.allow_all_manuscript,
        allow_missing_bio=args.allow_missing_bio,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(main_html.encode("utf-8"))
    print(
        f"BUILT_MAIN: {args.out} | shell={stats['shell']} | {stats['bytes']:,} B | "
        f"nodes={stats['nodes']} steps={stats['steps']} manuscript_figs={stats['manuscript_figs']} "
        f"process_figs={stats['process_figs']} refs={stats['references']}"
    )

    if args.mirror:
        mirror_written = False
        for max_w, q in [(1200, 78), (1050, 74), (900, 68), (760, 62), (640, 56), (520, 48)]:
            m_html, m_stats = build_html(
                cfg,
                base_dir,
                compress_max_w=max_w,
                quality=q,
                allow_leaks=args.allow_leaks,
                shell=args.shell,
                am_script=args.am_script,
                allow_all_manuscript=args.allow_all_manuscript,
                allow_missing_bio=args.allow_missing_bio,
            )
            if m_stats["bytes"] < args.mirror_limit:
                args.mirror.parent.mkdir(parents=True, exist_ok=True)
                args.mirror.write_bytes(m_html.encode("utf-8"))
                print(
                    f"BUILT_MIRROR: {args.mirror} | shell={m_stats['shell']} | {m_stats['bytes']:,} B (max_w={max_w}, q={q})"
                )
                mirror_written = True
                break
        if not mirror_written:
            print(f"FAIL: 无法将压缩镜像压至 {args.mirror_limit:,} B 以下", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
