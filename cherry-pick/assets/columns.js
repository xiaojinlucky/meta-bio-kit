// cherry-pick v3.2 columns.js
// 以 answer-me-with-html 原生主题与评论/标注/一键回复引擎为底盘，左栏统一为单一连续分析流，
// 通过显式 card_role（manuscript / process / wetlab / gap_bridge）清晰区分论文终图与过程辅图；
// 右栏展示核心参考文献完整未裁剪原图 + 精确 Panel 锚点，并与左栏滚动/点击/键盘翻步实时联动。
// 兼容旧版 walkthrough + projects HTML 的原地运行时融合；批注与评论由 am 原生运行时保存。
(() => {
  const config = JSON.parse(document.getElementById('review-config').textContent);
  const app = document.getElementById('review-app');
  const left = document.getElementById('review-left');
  const right = document.getElementById('review-reference-scroll');
  const pool = document.getElementById('review-pool');
  const follow = document.getElementById('review-follow');
  const tabs = document.getElementById('review-reference-tabs');
  const focus = document.getElementById('review-reference-focus');
  const empty = document.getElementById('review-empty');
  const tutCard = document.getElementById('review-tutorial-card');

  const rvSafe = (fn) => { try { fn(); } catch (err) { if (window.console) console.warn('[review-v3.2]', err && err.message); } };
  const rvStore = {
    get(key) { try { return window.localStorage ? localStorage.getItem(key) : null; } catch (e) { return null; } },
    set(key, value) { try { if (window.localStorage) localStorage.setItem(key, value); } catch (e) { /* 存储不可用时静默 */ } }
  };

  // ---------- 1. 构建单一连续流数据模型 + 独立 P#/R# 编号（原生 v3.1 或兼容旧版 walkthrough + projects） ----------
  const formatRefPanelCode = (refCode, targetPanel) => {
    const tp = String(targetPanel || '').trim();
    if (!tp) return refCode;
    let m = tp.match(/^(?:Panels?|Subpanels?)\s+([A-Za-z0-9]+(?:[\-–—][A-Za-z0-9]+)?)$/i);
    if (m) return refCode + '-' + m[1];
    m = tp.match(/^(?:Fig(?:ure)?\.?\s*\d+)([A-Za-z](?:[\-–—](?:\d+)?[A-Za-z])?)$/i);
    if (m) return refCode + '-' + m[1];
    if (/^[A-Za-z](?:[\-–—][A-Za-z])?$/.test(tp)) return refCode + '-' + tp;
    return refCode + ' · ' + tp;
  };

  // 确保每张核心参考文献完整原图都有简短中文编号 参考1..参考m 及面板徽章
  const refCodeByKey = new Map();
  let autoR = 1;
  const usedRCodes = new Set();
  for (const [rk, rm] of Object.entries(config.references || {})) {
    let rc = (rm && rm.code) ? String(rm.code).trim() : '';
    if (!rc) {
      while (usedRCodes.has('参考' + autoR)) autoR++;
      rc = '参考' + autoR++;
    }
    usedRCodes.add(rc);
    refCodeByKey.set(rk, rc);
    if (rm && !rm.code) rm.code = rc;
    const rNode = rm && rm.panel_id ? document.getElementById(rm.panel_id) : null;
    if (rNode) {
      rNode.setAttribute('data-ref-code', rc);
      const rHead = rNode.querySelector('.am-panel-head');
      if (rHead && !rHead.querySelector('.rv-code-r')) {
        const rb = document.createElement('span');
        rb.className = 'rv-code-badge rv-code-r';
        rb.setAttribute('data-ref-code', rc);
        rb.textContent = rc;
        rHead.prepend(rb);
      }
    }
  }

  const modules = [];
  const modById = new Map();
  const steps = [];
  const stepById = new Map();
  const aliasToStepId = new Map();
  const usedPCodes = new Set();
  let autoP = 1;

  const ensurePlotBadges = (card, plotCode, matches) => {
    if (!card) return;
    card.setAttribute('data-plot-code', plotCode);
    const head = card.querySelector('.am-panel-head');
    if (head && !head.querySelector('.rv-code-p')) {
      const pb = document.createElement('span');
      pb.className = 'rv-code-badge rv-code-p';
      pb.setAttribute('data-plot-code', plotCode);
      pb.textContent = plotCode;
      head.prepend(pb);
    }
    if (head && Array.isArray(matches) && matches.length > 0 && !head.querySelector('.rv-xref-badge')) {
      const codes = [];
      for (const m of matches) {
        const rc = m.ref_code || refCodeByKey.get(m.ref_key) || '';
        if (!rc) continue;
        const rpc = m.ref_panel_code || formatRefPanelCode(rc, m.target_panel);
        if (!codes.includes(rpc)) codes.push(rpc);
      }
      if (codes.length > 0) {
        const xb = document.createElement('span');
        xb.className = 'rv-xref-badge';
        xb.setAttribute('data-ref-codes', codes.join(','));
        xb.textContent = '对应 ' + codes.join(' · ');
        head.append(xb);
      }
    }
  };

  const registerModule = (mod) => {
    modules.push(mod);
    modById.set(mod.module_id, mod);
    for (const st of mod.steps) {
      let pc = st.code ? String(st.code).trim() : '';
      if (!pc) {
        while (usedPCodes.has('图' + autoP)) autoP++;
        pc = '图' + autoP++;
      }
      usedPCodes.add(pc);
      const normMatches = (Array.isArray(st.matches) ? st.matches : []).map(m => {
        const rc = m.ref_code || refCodeByKey.get(m.ref_key) || '';
        return Object.assign({}, m, {
          ref_code: rc,
          ref_panel_code: m.ref_panel_code || (rc ? formatRefPanelCode(rc, m.target_panel) : '')
        });
      });
      const enriched = Object.assign({}, st, { module_id: mod.module_id, code: pc, matches: normMatches });
      steps.push(enriched);
      stepById.set(st.step_id, enriched);
      aliasToStepId.set(st.step_id, st.step_id);
      if (Array.isArray(st.alias_ids)) {
        for (const a of st.alias_ids) if (a) aliasToStepId.set(a, st.step_id);
      }
      if (st.linked_panel_id) aliasToStepId.set(st.linked_panel_id, st.step_id);
      if (!aliasToStepId.has(pc)) aliasToStepId.set(pc, st.step_id);
      ensurePlotBadges(document.getElementById(st.step_id), pc, normMatches);
    }
  };

  const ensureMsBadge = (card, figureId) => {
    if (!card) return;
    card.classList.add('is-manuscript-fig');
    card.setAttribute('data-manuscript-fig', 'true');
    if (figureId) card.setAttribute('data-figure-id', figureId);
    const head = card.querySelector('.am-panel-head');
    if (head && !head.querySelector('.rv-ms-badge')) {
      const badge = document.createElement('span');
      badge.className = 'rv-ms-badge';
      badge.textContent = figureId ? ('正图 · ' + figureId) : '正图';
      head.append(badge);
    }
    for (const jb of card.querySelectorAll('[data-jump-paper], [data-jump-walkthrough]')) {
      jb.hidden = true;
    }
  };

  const navStream = document.getElementById('review-nav-stream') || document.getElementById('review-nav-walkthrough') || document.getElementById('review-nav-paper');

  if (config.stream && Array.isArray(config.stream.modules) && config.stream.modules.length > 0) {
    for (const mod of config.stream.modules) registerModule(mod);
  } else {
    // 兼容旧版 v2.3 / v3.0 静态 HTML：运行时无缝合并 walkthrough 与 projects 为单一连续流
    const projList = Array.isArray(config.projects) ? config.projects : [];
    const byProjId = new Map(projList.map(p => [p.panel_id, p]));
    const wtMods = (config.walkthrough && Array.isArray(config.walkthrough.modules)) ? config.walkthrough.modules : [];
    const linkedPanelIds = new Set();

    if (wtMods.length > 0) {
      for (const mod of wtMods) {
        const mergedSteps = [];
        for (const st of (mod.steps || [])) {
          const linked = st.linked_panel_id ? byProjId.get(st.linked_panel_id) : null;
          if (linked) linkedPanelIds.add(linked.panel_id);
          const isMs = Boolean(st.is_manuscript_fig || linked);
          const figId = st.figure_id || (linked ? (linked.label || '').split('·')[0].trim() : '');
          let matches = Array.isArray(st.matches) ? st.matches : null;
          if (!matches && linked && Array.isArray(linked.matches)) matches = linked.matches;
          const card = document.getElementById(st.step_id);
          if (isMs) ensureMsBadge(card, figId);
          mergedSteps.push({
            step_id: st.step_id,
            step_no: st.step_no || st.step_id,
            title: st.title || (linked ? linked.label : st.step_id),
            tutorial_chapter: st.tutorial_chapter || '',
            tutorial_step_idx: typeof st.tutorial_step_idx === 'number' ? st.tutorial_step_idx : -1,
            is_manuscript_fig: isMs,
            figure_id: figId,
            alias_ids: linked ? [linked.panel_id] : [],
            matches: matches || []
          });
        }
        registerModule({
          module_id: mod.module_id,
          nav_label: mod.nav_label || mod.title || mod.module_id,
          title: mod.title || mod.nav_label || mod.module_id,
          why_this_tool: mod.why_this_tool || '',
          tutorial_links: mod.tutorial_links || [],
          tutorial_roadmap: mod.tutorial_roadmap || [],
          community_tip: mod.community_tip || '',
          workflow_chain: mod.workflow_chain || '',
          steps: mergedSteps
        });
      }
      // 将未关联到过程步骤的剩余论文终图按顺序接到连续流末尾
      const unlinked = projList.filter(p => !linkedPanelIds.has(p.panel_id));
      const wtContainer = document.getElementById('review-left-walkthrough');
      const paperContainer = document.getElementById('review-left-paper');
      if (unlinked.length > 0 && wtContainer) {
        const banner = document.createElement('div');
        banner.className = 'wt-module-banner';
        const h3 = document.createElement('h3');
        h3.textContent = '补充正图';
        banner.append(h3);
        wtContainer.append(banner);
        const extraSteps = [];
        const navGroup = document.createElement('div');
        navGroup.className = 'review-nav-group';
        const modBtn = document.createElement('button');
        modBtn.type = 'button';
        modBtn.setAttribute('data-wt-module', 'M_EXTRA');
        modBtn.setAttribute('data-wt-target', unlinked[0].panel_id);
        modBtn.textContent = '补充正图';
        navGroup.append(modBtn);
        for (const p of unlinked) {
          const card = document.getElementById(p.panel_id);
          const figId = (p.label || p.panel_id).split('·')[0].trim();
          if (card) {
            ensureMsBadge(card, figId);
            wtContainer.append(card);
          }
          const sb = document.createElement('button');
          sb.type = 'button';
          sb.setAttribute('data-wt-target', p.panel_id);
          sb.setAttribute('data-manuscript-fig', 'true');
          sb.textContent = figId;
          navGroup.append(sb);
          extraSteps.push({
            step_id: p.panel_id,
            step_no: figId,
            title: p.label || p.panel_id,
            tutorial_chapter: '',
            tutorial_step_idx: -1,
            is_manuscript_fig: true,
            figure_id: figId,
            alias_ids: [],
            matches: Array.isArray(p.matches) ? p.matches : []
          });
        }
        if (navStream) navStream.append(navGroup);
        registerModule({
          module_id: 'M_EXTRA',
          nav_label: '补充正图',
          title: '补充正图',
          why_this_tool: '',
          tutorial_links: [],
          tutorial_roadmap: [],
          community_tip: '',
          workflow_chain: '',
          steps: extraSteps
        });
      }
      if (paperContainer) paperContainer.setAttribute('data-rv-merged', 'true');
    } else if (projList.length > 0) {
      // 纯论文面板旧版：按 group 组成单一连续流
      const groupOrder = [];
      const groupMap = new Map();
      for (const p of projList) {
        const g = p.group || 'fig1';
        if (!groupMap.has(g)) { groupOrder.push(g); groupMap.set(g, []); }
        groupMap.get(g).push(p);
      }
      for (const g of groupOrder) {
        const items = groupMap.get(g);
        const modSteps = items.map(p => {
          const figId = (p.label || p.panel_id).split('·')[0].trim();
          ensureMsBadge(document.getElementById(p.panel_id), figId);
          return {
            step_id: p.panel_id,
            step_no: figId,
            title: p.label || p.panel_id,
            tutorial_chapter: '',
            tutorial_step_idx: -1,
            is_manuscript_fig: true,
            figure_id: figId,
            alias_ids: [],
            matches: Array.isArray(p.matches) ? p.matches : []
          };
        });
        registerModule({
          module_id: g,
          nav_label: g,
          title: g,
          why_this_tool: '',
          tutorial_links: [],
          tutorial_roadmap: [],
          community_tip: '',
          workflow_chain: '',
          steps: modSteps
        });
      }
    }
  }

  if (app) {
    app.setAttribute('data-view', 'unified');
    if (!app.hasAttribute('data-ms-focus')) app.setAttribute('data-ms-focus', 'off');
  }
  const oldSwitch = document.getElementById('review-mode-switch');
  if (oldSwitch) oldSwitch.hidden = true;

  const streamPanels = steps.map(st => document.getElementById(st.step_id)).filter(Boolean);
  const msSteps = steps.filter(st => st.is_manuscript_fig);
  const rvOnlyMs = () => !!(app && app.getAttribute('data-ms-focus') === 'on');
  const rvVisibleSteps = () => (rvOnlyMs() && msSteps.length > 0) ? msSteps : steps;
  const rvVisiblePanels = () => rvVisibleSteps().map(st => document.getElementById(st.step_id)).filter(Boolean);

  // 为每个节点横幅标记是否包含正图，供「只看正图」模式自动收起无正图的空节点横幅
  rvSafe(() => {
    const banners = [...document.querySelectorAll('.review-left .wt-module-banner')];
    for (const banner of banners) {
      let hasMs = false;
      let cur = banner.nextElementSibling;
      while (cur && !cur.classList.contains('wt-module-banner')) {
        if (cur.classList.contains('is-manuscript-fig')) { hasMs = true; break; }
        cur = cur.nextElementSibling;
      }
      banner.setAttribute('data-has-ms', hasMs ? 'true' : 'false');
    }
  });

  const tutSlots = tutCard ? {
    kicker: tutCard.querySelector('.wt-tutorial-card-kicker'),
    chapter: tutCard.querySelector('.wt-tutorial-card-chapter'),
    toolkit: tutCard.querySelector('.wt-tutorial-card-toolkit'),
    jumpBtn: tutCard.querySelector('.wt-tutorial-jump-btn'),
    title: tutCard.querySelector('.wt-tutorial-card-title'),
    why: tutCard.querySelector('.wt-tutorial-card-why'),
    roadmap: tutCard.querySelector('.wt-tutorial-card-roadmap'),
    links: tutCard.querySelector('.wt-tutorial-card-links'),
    chain: tutCard.querySelector('.wt-tutorial-card-chain'),
    tip: tutCard.querySelector('.wt-tutorial-card-tip')
  } : null;

  const chosen = new Map();
  let activeStepId = null;
  let pending = false;
  let resizing = false;
  let jumpingUntil = 0;
  let rvMq = null;
  let rvOffset = () => 0;
  const rvIsNarrow = () => !!(rvMq && rvMq.matches && app.classList.contains('rv-sheet-ready'));
  let rvStepbar = null;
  let rvRefresh = () => {};
  let rvSheetSync = () => {};

  function showReference(activeKey, match) {
    const previous = right.querySelector('.am-panel');
    if (previous) pool.append(previous);
    if (!match) {
      empty.hidden = false;
      focus.textContent = '';
      return;
    }
    empty.hidden = true;
    const refMeta = config.references[match.ref_key];
    if (!refMeta) {
      empty.hidden = false;
      focus.textContent = '';
      return;
    }
    const node = document.getElementById(refMeta.panel_id);
    if (!node) return;
    for (const image of node.querySelectorAll('img')) { image.loading = 'eager'; image.decoding = 'sync'; }
    right.append(node);
    right.scrollTop = 0;
    const rightBox = right.closest ? right.closest('.review-right') : null;
    if (rightBox) rightBox.scrollTop = 0;
    const rcode = match.ref_code || refMeta.code || refCodeByKey.get(match.ref_key) || '';
    const rpc = match.ref_panel_code || (rcode ? formatRefPanelCode(rcode, match.target_panel) : '');
    const focusParts = [];
    if (match.focus) focusParts.push(match.focus);
    if (match.reason) focusParts.push(match.reason);
    focus.replaceChildren();
    if (rcode) {
      const rb = document.createElement('span');
      rb.className = 'rv-code-badge rv-code-r';
      rb.textContent = rcode;
      focus.append(rb);
    }
    if (match.target_panel) {
      const pb = document.createElement('span');
      pb.className = 'rv-xref-badge';
      pb.textContent = rpc && rpc !== rcode ? (rpc + ' · ' + match.target_panel) : match.target_panel;
      focus.append(pb);
    }
    const txtSpan = document.createElement('span');
    txtSpan.className = 'rv-focus-text';
    txtSpan.textContent = focusParts.join(' · ');
    focus.append(txtSpan);
    for (const button of tabs.children) button.setAttribute('aria-pressed', String(button.dataset.ref === match.ref_key && (button.dataset.panel || '') === (match.target_panel || '')));
    chosen.set(activeKey, match.ref_key);
  }

  function renderReferenceTabs(activeKey, matches) {
    tabs.replaceChildren();
    if (!matches || matches.length === 0) {
      showReference(activeKey, null);
      return;
    }
    for (const match of matches) {
      const refMeta = config.references[match.ref_key];
      if (!refMeta) continue;
      const rcode = match.ref_code || refMeta.code || refCodeByKey.get(match.ref_key) || '';
      const rpc = match.ref_panel_code || (rcode ? formatRefPanelCode(rcode, match.target_panel) : '');
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.ref = match.ref_key;
      button.dataset.panel = match.target_panel || '';
      if (rpc) {
        const badge = document.createElement('span');
        badge.className = 'rv-code-badge rv-code-r';
        badge.textContent = rpc;
        button.append(badge);
      }
      const lbl = document.createElement('span');
      lbl.textContent = refMeta.label + (match.target_panel ? ' · ' + match.target_panel : '');
      button.append(lbl);
      button.addEventListener('click', () => showReference(activeKey, match));
      tabs.append(button);
    }
    const preferred = matches.find(m => m.ref_key === chosen.get(activeKey)) || matches[0];
    showReference(activeKey, preferred);
  }

  function renderTutorialLinks(container, links) {
    if (!container) return;
    container.replaceChildren();
    if (!Array.isArray(links)) return;
    for (const link of links) {
      if (!link || typeof link.url !== 'string' || !/^https?:\/\//.test(link.url)) continue;
      const a = document.createElement('a');
      a.className = 'wt-tutorial-link';
      a.setAttribute('href', link.url);
      a.setAttribute('target', '_blank');
      a.setAttribute('rel', 'noopener noreferrer');
      const title = link.title || link.url;
      const sec = link.section || '';
      a.textContent = sec ? (title + ' · ' + sec) : title;
      if (sec) a.setAttribute('title', title + '（' + sec + '）');
      container.append(a);
    }
  }

  function renderTutorialBanner(mod, step) {
    if (!tutCard || !tutSlots) return;
    const hasMeta = mod && (
      mod.why_this_tool ||
      (Array.isArray(mod.tutorial_roadmap) && mod.tutorial_roadmap.length > 0) ||
      (Array.isArray(mod.tutorial_links) && mod.tutorial_links.length > 0) ||
      mod.workflow_chain ||
      mod.community_tip
    );
    if (!hasMeta || !step) {
      tutCard.hidden = true;
      tutCard.setAttribute('data-mode', 'hidden');
      return;
    }
    tutCard.hidden = false;
    tutCard.setAttribute('data-mode', 'full');
    if (tutSlots.kicker) tutSlots.kicker.textContent = '参考教程';
    if (tutSlots.chapter) {
      tutSlots.chapter.hidden = !step.tutorial_chapter;
      tutSlots.chapter.textContent = step.tutorial_chapter || '';
    }
    if (tutSlots.toolkit) { tutSlots.toolkit.hidden = true; tutSlots.toolkit.textContent = ''; }
    if (tutSlots.jumpBtn) { tutSlots.jumpBtn.hidden = true; tutSlots.jumpBtn.dataset.jumpTarget = ''; }
    if (tutSlots.title) { tutSlots.title.hidden = false; tutSlots.title.textContent = step.title || ''; }
    if (tutSlots.why) {
      tutSlots.why.hidden = !mod.why_this_tool;
      tutSlots.why.textContent = mod.why_this_tool ? ('选用理由：' + mod.why_this_tool) : '';
    }
    if (tutSlots.roadmap) {
      const roadmap = Array.isArray(mod.tutorial_roadmap) ? mod.tutorial_roadmap : [];
      tutSlots.roadmap.hidden = roadmap.length === 0;
      tutSlots.roadmap.replaceChildren();
      const activeIdx = typeof step.tutorial_step_idx === 'number' ? step.tutorial_step_idx : -1;
      for (let i = 0; i < roadmap.length; i++) {
        const chip = document.createElement('span');
        chip.className = 'wt-roadmap-chip';
        const isActive = i === activeIdx;
        chip.setAttribute('data-active', isActive ? 'true' : 'false');
        if (isActive) chip.setAttribute('aria-current', 'step');
        chip.textContent = (i + 1) + '. ' + roadmap[i];
        tutSlots.roadmap.append(chip);
      }
    }
    renderTutorialLinks(tutSlots.links, mod.tutorial_links);
    if (tutSlots.chain) {
      tutSlots.chain.hidden = !mod.workflow_chain;
      tutSlots.chain.textContent = mod.workflow_chain ? ('分析步骤：' + mod.workflow_chain) : '';
    }
    if (tutSlots.tip) {
      tutSlots.tip.hidden = !mod.community_tip;
      tutSlots.tip.textContent = mod.community_tip ? ('检索参考：' + mod.community_tip) : '';
    }
  }

  function selectStep(rawId) {
    const id = aliasToStepId.get(rawId) || rawId;
    if (!stepById.has(id)) return;
    if (id === activeStepId) return;
    if (activeStepId && document.getElementById(activeStepId)) {
      document.getElementById(activeStepId).classList.remove('review-active');
    }
    activeStepId = id;
    const step = stepById.get(id);
    const mod = modById.get(step.module_id);
    const el = document.getElementById(id);
    if (el) {
      el.classList.add('review-active');
      for (const image of el.querySelectorAll('img')) { image.loading = 'eager'; image.decoding = 'sync'; }
    }
    const msTag = step.is_manuscript_fig
      ? ('（正图' + (step.figure_id ? ' · ' + step.figure_id : '') + '）')
      : '';
    if (follow) {
      follow.textContent = (config.ui.follow_label || '当前看') + ' ' + step.code + ' · ' + step.title + msTag;
    }
    renderTutorialBanner(mod, step);
    const matches = Array.isArray(step.matches) ? step.matches : [];
    renderReferenceTabs(id, matches);

    for (const button of document.querySelectorAll('[data-wt-module]')) {
      button.setAttribute('aria-current', String(button.dataset.wtModule === step.module_id));
    }
    for (const button of document.querySelectorAll('[data-review-group]')) {
      button.setAttribute('aria-current', String(button.dataset.reviewGroup === step.module_id));
    }
    for (const button of document.querySelectorAll('[data-wt-target]:not([data-wt-module]), [data-review-target]:not([data-review-group])')) {
      const target = button.dataset.wtTarget || button.dataset.reviewTarget;
      button.setAttribute('aria-current', String(target === id));
    }
    history.replaceState(null, '', '#' + id);
    window.__reviewActive = {
      mode: 'unified',
      moduleId: step.module_id,
      stepId: id,
      plotCode: step.code,
      isManuscriptFig: !!step.is_manuscript_fig,
      figureId: step.figure_id || null,
      matches: matches.map(m => m.ref_key),
      refCodes: matches.map(m => m.ref_panel_code || m.ref_code).filter(Boolean)
    };
    rvRefresh();
  }

  function scrollToElement(id, recenter) {
    const resolved = aliasToStepId.get(id) || id;
    const node = document.getElementById(resolved);
    if (!node) return;
    if (rvIsNarrow()) {
      if (recenter && window.scrollY <= 0) return;
      window.scrollTo(0, Math.max(0, window.scrollY + node.getBoundingClientRect().top - rvOffset() - 8));
      return;
    }
    left.scrollTop += node.getBoundingClientRect().top - left.getBoundingClientRect().top - 8;
  }

  function jumpStep(rawId) {
    const id = aliasToStepId.get(rawId) || rawId;
    if (!stepById.has(id)) return;
    jumpingUntil = Date.now() + 260;
    scrollToElement(id);
    selectStep(id);
  }

  function followScroll() {
    if (pending || resizing || Date.now() < jumpingUntil) return;
    pending = true;
    requestAnimationFrame(() => {
      pending = false;
      if (Date.now() < jumpingUntil) return;
      const narrow = rvIsNarrow();
      const visPanels = rvVisiblePanels();
      const atBottom = narrow
        ? (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4)
        : (left.scrollHeight > left.clientHeight + 4 && left.scrollTop + left.clientHeight >= left.scrollHeight - 4);
      if (atBottom && visPanels.length > 0) {
        selectStep(visPanels[visPanels.length - 1].id);
        return;
      }
      const bounds = narrow
        ? { top: rvOffset(), bottom: window.innerHeight - (parseFloat(app.style.getPropertyValue('--rv-bar-h')) || 0) }
        : left.getBoundingClientRect();
      let visible = null;
      let largest = 0;
      for (const panel of visPanels) {
        const rect = panel.getBoundingClientRect();
        const height = Math.max(0, Math.min(rect.bottom, bounds.bottom) - Math.max(rect.top, bounds.top));
        if (height > largest) { largest = height; visible = panel; }
      }
      if (visible) selectStep(visible.id);
    });
  }

  for (const button of document.querySelectorAll('[data-wt-target]')) {
    button.addEventListener('click', () => jumpStep(button.dataset.wtTarget));
  }
  for (const button of document.querySelectorAll('[data-review-target]')) {
    button.addEventListener('click', () => jumpStep(button.dataset.reviewTarget));
  }

  left.addEventListener('scroll', followScroll, { passive: true });
  window.addEventListener('scroll', () => { if (rvIsNarrow()) followScroll(); }, { passive: true });
  window.addEventListener('resize', () => {
    if (resizing) return;
    resizing = true;
    const curId = activeStepId;
    requestAnimationFrame(() => {
      if (curId) scrollToElement(curId, true);
      resizing = false;
    });
  });
  left.addEventListener('click', event => {
    if (event.target.closest('button, a, summary, textarea, input, select, .am-comment, .am-remark-pop')) return;
    const panel = event.target.closest('.am-panel');
    if (panel && stepById.has(panel.id)) selectStep(panel.id);
  });

  const dialog = document.getElementById('review-zoom');
  if (dialog) {
    const zoomImage = dialog.querySelector('img');
    const zoomTitle = dialog.querySelector('.review-zoom-title');
    dialog.querySelector('button').addEventListener('click', () => dialog.close());
    zoomImage.addEventListener('click', () => zoomImage.classList.toggle('review-native-size'));
    function enlarge(image) {
      zoomImage.src = image.src;
      zoomImage.alt = image.alt;
      zoomImage.classList.remove('review-native-size');
      zoomTitle.textContent = image.alt;
      dialog.showModal();
    }
    const colsEl = document.querySelector('.review-columns');
    if (colsEl) {
      colsEl.addEventListener('click', event => {
        if (event.target.matches('.am-figure img')) enlarge(event.target);
      });
      colsEl.addEventListener('keydown', event => {
        if (event.key === 'Enter' && event.target.matches('.am-figure img')) enlarge(event.target);
      });
    }
    for (const image of document.querySelectorAll('.am-figure img')) image.tabIndex = 0;
    dialog.addEventListener('close', () => { zoomImage.removeAttribute('src'); });
  }

  // ===== v3.1 阅读层增强：全部失败安全 =====
  const rvAlready = !!document.querySelector('.review-display, .review-splitter');

  // 0) 顶栏终图辅助工具（定位终图下拉 + 仅高亮终图开关；若旧版升级后尚无 DOM 则自动补建）
  rvSafe(() => {
    const masthead = document.querySelector('.review-masthead');
    let tools = document.getElementById('review-ms-tools');
    if (!tools && masthead && msSteps.length > 0) {
      tools = document.createElement('div');
      tools.id = 'review-ms-tools';
      tools.className = 'review-ms-tools';
      tools.setAttribute('role', 'group');
      tools.setAttribute('aria-label', '正图快速定位');

      const jumpDetails = document.createElement('details');
      jumpDetails.className = 'review-ms-jump';
      const sum = document.createElement('summary');
      sum.className = 'review-ms-jump-btn';
      sum.textContent = '正图目录（' + msSteps.length + '）';
      const pop = document.createElement('div');
      pop.className = 'review-ms-jump-pop';
      for (const st of msSteps) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'review-ms-jump-item';
        btn.dataset.streamTarget = st.step_id;
        const pc = document.createElement('span');
        pc.className = 'rv-code-badge rv-code-p';
        pc.textContent = st.code;
        const fig = document.createElement('span');
        fig.className = 'review-ms-jump-fig';
        fig.textContent = st.figure_id || st.code;
        const ttl = document.createElement('span');
        ttl.className = 'review-ms-jump-title';
        ttl.textContent = st.title;
        btn.append(pc, fig, ttl);
        pop.append(btn);
      }
      jumpDetails.append(sum, pop);

      const focusBtn = document.createElement('button');
      focusBtn.type = 'button';
      focusBtn.className = 'review-ms-focus-btn';
      focusBtn.dataset.msFocus = 'toggle';
      focusBtn.setAttribute('aria-pressed', 'false');
      focusBtn.textContent = '只看正图';

      tools.append(jumpDetails, focusBtn);
      const toolbar = masthead.querySelector('.am-toolbar');
      if (toolbar) masthead.insertBefore(tools, toolbar);
      else masthead.append(tools);
    }
    if (!tools) return;
    const jumpDetails = tools.querySelector('.review-ms-jump');
    if (jumpDetails) {
      const sum = jumpDetails.querySelector('summary');
      for (const item of jumpDetails.querySelectorAll('[data-stream-target]')) {
        item.addEventListener('click', () => {
          jumpStep(item.dataset.streamTarget);
          jumpDetails.open = false;
        });
      }
      document.addEventListener('click', ev => { if (jumpDetails.open && !jumpDetails.contains(ev.target)) jumpDetails.open = false; });
      document.addEventListener('keydown', ev => {
        if (ev.key === 'Escape' && jumpDetails.open) {
          jumpDetails.open = false;
          if (sum) sum.focus();
        }
      });
    }
    const focusBtn = tools.querySelector('[data-ms-focus="toggle"]');
    if (focusBtn) {
      focusBtn.addEventListener('click', () => {
        const next = focusBtn.getAttribute('aria-pressed') !== 'true';
        focusBtn.setAttribute('aria-pressed', String(next));
        focusBtn.textContent = next ? '查看全部' : '只看正图';
        if (app) app.setAttribute('data-ms-focus', next ? 'on' : 'off');
        if (next && msSteps.length > 0) {
          const curSt = activeStepId ? stepById.get(activeStepId) : null;
          if (!curSt || !curSt.is_manuscript_fig) {
            const curIdx = steps.findIndex(s => s.step_id === activeStepId);
            const nextMs = steps.slice(Math.max(0, curIdx)).find(s => s.is_manuscript_fig) || msSteps[0];
            if (nextMs) jumpStep(nextMs.step_id);
          } else {
            scrollToElement(activeStepId, true);
          }
        } else if (activeStepId) {
          scrollToElement(activeStepId, true);
        }
        rvRefresh();
      });
    }
  });

  // 1) 左栏标题条：栏名 + 当前逻辑节点的步骤芯片（终图带 ★ 标记）+ 上一步/下一步
  rvSafe(() => {
    const title = left && left.parentElement ? left.parentElement.querySelector('.review-column-title') : null;
    if (!title) return;
    const existing = title.querySelector('.review-stepbar');
    if (existing) { rvStepbar = existing; return; }
    const name = document.createElement('span');
    name.className = 'review-column-name';
    name.textContent = title.textContent;
    title.replaceChildren(name);
    rvStepbar = document.createElement('div');
    rvStepbar.className = 'review-stepbar';
    rvStepbar.setAttribute('role', 'group');
    rvStepbar.setAttribute('aria-label', '当前节点步骤');
    title.append(rvStepbar);
  });

  const rvNavLabel = (id, fallback) => {
    const esc = (window.CSS && CSS.escape) ? CSS.escape(id) : String(id).replace(/["\\]/g, '\\$&');
    const btn = document.querySelector('[data-wt-target="' + esc + '"]:not([data-wt-module]), [data-review-target="' + esc + '"]:not([data-review-group])');
    return btn ? btn.textContent.trim() : fallback;
  };
  const rvOrder = () => rvVisibleSteps().map(s => s.step_id);
  const rvGo = (delta) => {
    const order = rvOrder();
    const idx = order.indexOf(activeStepId);
    const next = order[idx + delta];
    if (next) jumpStep(next);
  };

  rvRefresh = () => rvSafe(() => {
    if (!rvStepbar) return;
    const cur = activeStepId;
    let items = [];
    if (cur && stepById.has(cur)) {
      const mod = modById.get(stepById.get(cur).module_id);
      const modSteps = (mod && mod.steps ? mod.steps : []).filter(s => !rvOnlyMs() || s.is_manuscript_fig);
      items = modSteps.map(s => ({
        id: s.step_id,
        code: s.code,
        label: s.code || rvNavLabel(s.step_id, (s.step_no || s.step_id).replace(/^步骤\s*/, '')),
        full: (s.code ? s.code + ' · ' : '') + (s.title || '') + (s.is_manuscript_fig ? '（正图' + (s.figure_id ? ' · ' + s.figure_id : '') + '）' : ''),
        isMs: !!s.is_manuscript_fig
      }));
    }
    const order = rvOrder();
    const idx = order.indexOf(cur);
    const ae = document.activeElement;
    const focusKey = ae && rvStepbar.contains(ae) ? (ae.dataset.stepTarget ? 'step' : (ae.getAttribute('aria-label') || '')) : null;
    const mk = (text, label, onClick, disabled) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'review-step-arrow';
      b.textContent = text;
      b.setAttribute('aria-label', label);
      b.title = label + '（←/→）';
      b.disabled = disabled;
      b.addEventListener('click', onClick);
      return b;
    };
    const prevTrack = rvStepbar.querySelector('.review-stepbar-track');
    const prevTrackScroll = prevTrack ? prevTrack.scrollLeft : 0;
    const prevModId = rvStepbar.dataset.moduleId || '';
    const curModId = (cur && stepById.has(cur)) ? stepById.get(cur).module_id : '';
    const prevBtn = mk('‹', '上一步', () => rvGo(-1), idx <= 0);
    const nextBtn = mk('›', '下一步', () => rvGo(1), idx < 0 || idx >= order.length - 1);
    const track = document.createElement('div');
    track.className = 'review-stepbar-track';
    for (const it of items) {
      const b = document.createElement('button');
      b.type = 'button';
      b.dataset.stepTarget = it.id;
      if (it.code) b.setAttribute('data-plot-code', it.code);
      if (it.isMs) b.setAttribute('data-manuscript-fig', 'true');
      b.textContent = it.label;
      b.title = it.full;
      b.setAttribute('aria-current', String(it.id === cur));
      b.addEventListener('click', () => jumpStep(it.id));
      track.append(b);
    }
    track.addEventListener('wheel', ev => {
      if (track.scrollWidth > track.clientWidth + 1 && Math.abs(ev.deltaY) > Math.abs(ev.deltaX)) {
        ev.preventDefault();
        track.scrollLeft += ev.deltaY;
      }
    }, { passive: false });
    rvStepbar.dataset.moduleId = curModId;
    rvStepbar.replaceChildren(prevBtn, track, nextBtn);
    if (prevModId === curModId && prevTrackScroll > 0) track.scrollLeft = prevTrackScroll;
    if (focusKey) {
      let f = null;
      if (focusKey === 'step') f = rvStepbar.querySelector('[aria-current="true"]');
      else f = [...rvStepbar.querySelectorAll('.review-step-arrow')].find(x => x.getAttribute('aria-label') === focusKey && !x.disabled);
      if (!f) f = rvStepbar.querySelector('[aria-current="true"]');
      if (f) f.focus({ preventScroll: true });
    }
    const activeChip = track.querySelector('[aria-current="true"]');
    if (activeChip && track.scrollWidth > track.clientWidth + 1) {
      const tr = track.getBoundingClientRect();
      const cr = activeChip.getBoundingClientRect();
      if (cr.left < tr.left + 8) track.scrollLeft += cr.left - tr.left - 8;
      else if (cr.right > tr.right - 8) track.scrollLeft += cr.right - tr.right + 8;
    }
    const activeTab = navStream ? navStream.querySelector('[aria-current="true"][data-wt-module],[aria-current="true"][data-review-group]') : null;
    if (navStream && activeTab && navStream.scrollWidth > navStream.clientWidth) {
      const pr = navStream.getBoundingClientRect();
      const tr = activeTab.getBoundingClientRect();
      if (tr.left < pr.left || tr.right > pr.right) navStream.scrollLeft += tr.left - pr.left - 24;
    }
    if (follow) follow.title = follow.textContent;
    rvSheetSync();
  });

  // 2) 顶栏：主题 / 明暗 / A− A+ 收进「显示」菜单
  rvSafe(() => {
    const bar = document.querySelector('.review-masthead .am-toolbar');
    if (!bar || rvAlready) return;
    const theme = bar.querySelector('select[data-am="theme"]');
    const mode = bar.querySelector('select[data-am="mode"]');
    const down = bar.querySelector('[data-am="scale-down"]');
    const up = bar.querySelector('[data-am="scale-up"]');
    if (!theme && !mode) return;
    const box = document.createElement('details');
    box.className = 'review-display';
    const sum = document.createElement('summary');
    sum.className = 'am-btn';
    sum.textContent = '显示';
    const pop = document.createElement('div');
    pop.className = 'review-display-pop';
    for (const sel of [theme, mode]) { if (sel) pop.append(sel.closest('label') || sel); }
    if (down && up) {
      const row = document.createElement('div');
      row.className = 'review-display-scale';
      const lab = document.createElement('span');
      lab.textContent = '字号';
      const grp = document.createElement('span');
      grp.append(down, up);
      row.append(lab, grp);
      pop.append(row);
    }
    box.append(sum, pop);
    bar.prepend(box);
    document.addEventListener('click', ev => { if (box.open && !box.contains(ev.target)) box.open = false; });
    document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && box.open) { box.open = false; sum.focus(); } });
  });

  // 3) 段首「xx：」加粗标签变成段内小标题
  rvSafe(() => {
    const isBlankText = n => n && n.nodeType === 3 && !n.textContent.trim();
    for (const p of document.querySelectorAll('.review-columns .am-md p, #review-pool .am-md p')) {
      let first = p.firstChild;
      while (isBlankText(first)) first = first.nextSibling;
      if (!first || first.nodeType !== 1 || first.tagName !== 'STRONG') continue;
      const label = first.textContent.trim();
      if (p.textContent.trim() === label) { p.classList.add('review-lead-only'); continue; }
      if (/[：:]$/.test(label)) first.classList.add('review-lead');
    }
  });

  // 4) 左栏节点横幅：保留标题和理由，路线/链接/检索提示折叠
  rvSafe(() => {
    for (const banner of document.querySelectorAll('.wt-module-banner')) {
      if (banner.querySelector('.wt-module-more')) continue;
      const parts = [...banner.querySelectorAll(':scope > .wt-module-chain, :scope > .wt-module-links, :scope > .wt-module-tip')];
      if (parts.length === 0) continue;
      const more = document.createElement('details');
      more.className = 'wt-module-more';
      const s = document.createElement('summary');
      s.textContent = '步骤与教程';
      more.append(s, ...parts);
      banner.append(more);
    }
  });

  // 5) 右栏教程卡：章节 + 路线 + 链接常显；说明折叠
  rvSafe(() => {
    if (!tutCard || !tutSlots || tutCard.querySelector('.wt-tutorial-more')) return;
    tutCard.classList.add('review-tut-hide-title');
    const parts = [tutSlots.why, tutSlots.chain, tutSlots.tip].filter(Boolean);
    if (parts.length === 0) return;
    const more = document.createElement('details');
    more.className = 'wt-tutorial-more';
    const s = document.createElement('summary');
    s.textContent = '方法说明';
    more.append(s, ...parts);
    tutCard.append(more);
  });

  // 6) 可拖动分隔条（30%–70%，双击复位，键盘 ←/→ 微调，记忆到本机）
  rvSafe(() => {
    const cols = document.querySelector('.review-columns');
    const sections = cols ? cols.querySelectorAll(':scope > .review-column') : [];
    if (!cols || sections.length < 2 || rvAlready) return;
    const bar = document.createElement('div');
    bar.className = 'review-splitter';
    bar.setAttribute('role', 'separator');
    bar.setAttribute('aria-orientation', 'vertical');
    bar.setAttribute('aria-label', '拖动调整左右栏宽度');
    bar.setAttribute('aria-valuemin', '30');
    bar.setAttribute('aria-valuemax', '70');
    bar.tabIndex = 0;
    sections[0].after(bar);
    const apply = (pct, save) => {
      const v = Math.min(70, Math.max(30, Math.round(pct * 10) / 10));
      cols.style.setProperty('--rv-split', v + '%');
      bar.setAttribute('aria-valuenow', String(Math.round(v)));
      if (save) rvStore.set('review-split-v2', String(v));
      return v;
    };
    const stored = parseFloat(rvStore.get('review-split-v2'));
    let current = apply(Number.isFinite(stored) ? stored : 52, false);
    const settle = () => {
      const curId = activeStepId;
      requestAnimationFrame(() => { if (curId) scrollToElement(curId, true); resizing = false; });
    };
    bar.addEventListener('pointerdown', ev => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      resizing = true;
      bar.classList.add('is-dragging');
      try { bar.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
      const rect = cols.getBoundingClientRect();
      const move = e2 => { current = apply((e2.clientX - rect.left) / rect.width * 100, false); };
      const end = () => {
        bar.classList.remove('is-dragging');
        bar.removeEventListener('pointermove', move);
        bar.removeEventListener('pointerup', end);
        bar.removeEventListener('pointercancel', end);
        apply(current, true);
        settle();
      };
      bar.addEventListener('pointermove', move);
      bar.addEventListener('pointerup', end);
      bar.addEventListener('pointercancel', end);
    });
    bar.addEventListener('dblclick', () => { resizing = true; current = apply(52, true); settle(); });
    bar.addEventListener('keydown', ev => {
      if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight') return;
      ev.preventDefault();
      ev.stopPropagation();
      resizing = true;
      current = apply(current + (ev.key === 'ArrowLeft' ? -2 : 2), true);
      settle();
    });
  });

  // 7) 键盘翻步：←/→ 或 K/J
  rvSafe(() => {
    document.addEventListener('keydown', ev => {
      if (ev.defaultPrevented || ev.altKey || ev.ctrlKey || ev.metaKey) return;
      const t = ev.target;
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
      if (ev.isComposing) return;
      const zoom = document.getElementById('review-zoom');
      if (zoom && zoom.open) return;
      if (document.querySelector('.am-remark-pop:not([hidden]), .am-lightbox:not([hidden]), details.review-display[open], details.review-ms-jump[open], #review-app[data-rv-sheet="open"]')) return;
      if (t && t.closest && t.closest('.am-toolbar, .am-remark-pop, .am-comment, [role="separator"], summary')) return;
      try { if (document.querySelector('dialog[open], [popover]:popover-open')) return; } catch (e) { if (document.querySelector('dialog[open]')) return; }
      let delta = 0;
      if (ev.key === 'ArrowRight' || ev.key === 'j' || ev.key === 'J') delta = 1;
      else if (ev.key === 'ArrowLeft' || ev.key === 'k' || ev.key === 'K') delta = -1;
      if (!delta) return;
      ev.preventDefault();
      rvGo(delta);
    });
  });

  // 7b) A−/A+ 后回到当前步骤
  rvSafe(() => {
    window.addEventListener('am-scale', () => {
      const curId = activeStepId;
      resizing = true;
      requestAnimationFrame(() => requestAnimationFrame(() => { if (curId) scrollToElement(curId, true); resizing = false; }));
    });
  });

  // 9) 标注模式状态条（am 存在时启用）
  rvSafe(() => {
    const btn = document.querySelector('.review-masthead [data-am="remark"]');
    if (!btn || !app || typeof MutationObserver === 'undefined') return;
    let bar = document.querySelector('.review-remark-status');
    if (!bar) {
      bar = document.createElement('div');
      bar.className = 'review-remark-status';
      bar.setAttribute('role', 'status');
      bar.hidden = true;
      const msg = document.createElement('span');
      msg.className = 'review-remark-msg';
      msg.textContent = '点击任一段落即可标注';
      const count = document.createElement('span');
      count.className = 'review-remark-count';
      const exit = document.createElement('button');
      exit.type = 'button';
      exit.className = 'review-remark-exit';
      exit.textContent = '完成';
      bar.append(msg, count, exit);
      app.append(bar);
    }
    const count = bar.querySelector('.review-remark-count');
    const exit = bar.querySelector('.review-remark-exit');
    const sync = () => {
      const on = btn.getAttribute('aria-pressed') === 'true';
      app.setAttribute('data-rv-remark', on ? 'on' : 'off');
      bar.hidden = !on;
      let n = 0;
      try { n = typeof window.__amRemarkData === 'function' ? window.__amRemarkData().length : 0; } catch (e) { n = 0; }
      count.textContent = n ? '已标 ' + n + ' 处' : '';
    };
    exit.addEventListener('click', ev => {
      ev.stopPropagation();
      if (btn.getAttribute('aria-pressed') === 'true') btn.click();
      if (!(btn.closest && btn.closest('[inert]'))) btn.focus({ preventScroll: true });
    });
    new MutationObserver(sync).observe(btn, { attributes: true, attributeFilter: ['aria-pressed'] });
    document.addEventListener('am-remark-change', sync);
    sync();
  });

  // 10) 窄屏（≤780px）：整页单一滚动 + 右栏底部抽屉
  rvSafe(() => {
    if (!app || !window.matchMedia || typeof window.scrollTo !== 'function') return;
    const rightCol = right && right.closest ? right.closest('.review-column') : null;
    const leftCol = left && left.closest ? left.closest('.review-column') : null;
    if (!rightCol || !leftCol || rightCol === leftCol) return;
    rvMq = window.matchMedia('(max-width: 780px)');
    rightCol.classList.add('review-right-col');
    if (!rightCol.id) rightCol.id = 'review-right-col';
    const nav = document.querySelector('.review-nav');
    const leftTitle = leftCol.querySelector('.review-column-title');
    const rightTitle = rightCol.querySelector('.review-column-title');
    const masthead = document.querySelector('.review-masthead');

    let sheetBar = document.querySelector('.review-sheet-bar');
    if (!sheetBar) {
      sheetBar = document.createElement('button');
      sheetBar.type = 'button';
      sheetBar.className = 'review-sheet-bar';
      const step = document.createElement('span');
      step.className = 'review-sheet-step';
      const sum = document.createElement('span');
      sum.className = 'review-sheet-sum';
      const cta = document.createElement('span');
      cta.className = 'review-sheet-cta';
      cta.setAttribute('aria-hidden', 'true');
      cta.textContent = '展开 ▴';
      sheetBar.append(step, sum, cta);
      app.append(sheetBar);
    }
    sheetBar.setAttribute('aria-controls', rightCol.id);
    sheetBar.setAttribute('aria-expanded', 'false');
    let backdrop = document.querySelector('.review-sheet-backdrop');
    if (!backdrop) {
      backdrop = document.createElement('div');
      backdrop.className = 'review-sheet-backdrop';
      app.append(backdrop);
    }
    let closeBtn = rightCol.querySelector('.review-sheet-close');
    if (!closeBtn && rightTitle) {
      closeBtn = document.createElement('button');
      closeBtn.type = 'button';
      closeBtn.className = 'review-sheet-close';
      closeBtn.setAttribute('aria-label', '收起对应文献');
      closeBtn.textContent = '收起 ▾';
      rightTitle.append(closeBtn);
    }
    const inertTargets = () => [masthead, nav, leftCol, sheetBar, document.querySelector('.review-remark-status')].filter(Boolean);
    const isOpen = () => app.getAttribute('data-rv-sheet') === 'open';
    const measure = () => {
      app.style.setProperty('--rv-nav-h', (nav ? nav.offsetHeight : 0) + 'px');
      app.style.setProperty('--rv-bar-h', (rvIsNarrow() ? sheetBar.offsetHeight : 0) + 'px');
      app.style.setProperty('--rv-title-h', (leftTitle ? leftTitle.offsetHeight : 0) + 'px');
    };
    rvOffset = () => {
      if (!rvIsNarrow()) return 0;
      return (nav ? nav.getBoundingClientRect().height : 0) + (leftTitle ? leftTitle.getBoundingClientRect().height : 0);
    };
    const setOpen = (open, restoreFocus) => {
      if (open && !rvIsNarrow()) return;
      app.setAttribute('data-rv-sheet', open ? 'open' : 'closed');
      sheetBar.setAttribute('aria-expanded', String(open));
      document.documentElement.classList.toggle('rv-sheet-lock', open);
      if (open) {
        rightCol.setAttribute('role', 'dialog');
        rightCol.setAttribute('aria-modal', 'true');
        rightCol.setAttribute('aria-label', rightTitle ? rightTitle.textContent.replace(/收起 ▾$/, '').trim() : '对应文献');
      } else {
        rightCol.removeAttribute('role');
        rightCol.removeAttribute('aria-modal');
        rightCol.removeAttribute('aria-label');
      }
      for (const el of inertTargets()) { if (open) el.setAttribute('inert', ''); else el.removeAttribute('inert'); }
      if (open && closeBtn) closeBtn.focus({ preventScroll: true });
      if (!open && restoreFocus && rvIsNarrow()) sheetBar.focus({ preventScroll: true });
    };
    sheetBar.addEventListener('click', () => setOpen(!isOpen(), true));
    if (closeBtn) closeBtn.addEventListener('click', ev => { ev.stopPropagation(); setOpen(false, true); });
    backdrop.addEventListener('click', () => setOpen(false, true));
    document.addEventListener('keydown', ev => {
      if (ev.key !== 'Escape' || !isOpen()) return;
      const zoom = document.getElementById('review-zoom');
      if (zoom && zoom.open) return;
      if (document.querySelector('.am-remark-pop:not([hidden])')) return;
      setOpen(false, true);
    }, true);
    rvSheetSync = () => rvSafe(() => {
      const cur = activeStepId;
      const st = cur ? stepById.get(cur) : null;
      const label = st ? (st.code || rvNavLabel(cur, (st.step_no || cur).replace(/^步骤\s*/, ''))) : '';
      const n = tabs ? tabs.children.length : 0;
      const parts = [];
      if (st && st.is_manuscript_fig) parts.push('正图' + (st.figure_id ? ' ' + st.figure_id : ''));
      const refCodes = st && Array.isArray(st.matches) ? st.matches.map(m => m.ref_panel_code || m.ref_code).filter(Boolean) : [];
      if (refCodes.length > 0) parts.push('对应 ' + refCodes.join(' · '));
      else if (n > 0) parts.push('文献图 ' + n + ' 张');
      else if (empty && !empty.hidden) parts.push(empty.textContent.trim());
      if (tutCard && !tutCard.hidden) parts.push('参考教程');
      sheetBar.querySelector('.review-sheet-step').textContent = label;
      sheetBar.querySelector('.review-sheet-sum').textContent = parts.join(' · ');
      sheetBar.setAttribute('aria-label', (label ? label + '：' : '') + parts.join('，') + '。点按展开');
    });
    let rvWasNarrow = !!rvMq.matches;
    const onMq = () => {
      const fromWide = !!rvMq.matches && !rvWasNarrow;
      rvWasNarrow = !!rvMq.matches;
      app.classList.add('rv-sheet-ready');
      if (!rvMq.matches && isOpen()) setOpen(false, false);
      if (!isOpen()) app.setAttribute('data-rv-sheet', 'closed');
      measure();
      const curId = activeStepId;
      resizing = true;
      const force = fromWide && curId && !(streamPanels[0] && streamPanels[0].id === curId);
      requestAnimationFrame(() => requestAnimationFrame(() => { measure(); if (curId) scrollToElement(curId, !force); rvSheetSync(); resizing = false; }));
    };
    app.classList.add('rv-sheet-ready');
    document.documentElement.classList.add('rv-sheet-ready');
    app.setAttribute('data-rv-sheet', 'closed');
    measure();
    if (rvMq.addEventListener) rvMq.addEventListener('change', onMq); else if (rvMq.addListener) rvMq.addListener(onMq);
    window.addEventListener('resize', measure);
    window.addEventListener('am-scale', () => requestAnimationFrame(measure));
  });

  // 8) 地址栏锚点：支持 canonical step_id 与历史 alias_id（如 panel-P1）
  const rvHash = () => { try { return decodeURIComponent(location.hash.slice(1)); } catch (e) { return location.hash.slice(1); } };
  rvSafe(() => {
    window.addEventListener('hashchange', () => {
      const id = aliasToStepId.get(rvHash());
      if (id && stepById.has(id)) jumpStep(id);
    });
  });

  const initial = aliasToStepId.get(rvHash());
  if (initial && stepById.has(initial)) {
    jumpStep(initial);
  } else if (steps.length > 0) {
    jumpStep(steps[0].step_id);
    if (rvIsNarrow()) {
      window.scrollTo(0, 0);
      let touched = false;
      const mark = () => { touched = true; };
      for (const ev of ['wheel', 'touchstart', 'keydown', 'pointerdown']) window.addEventListener(ev, mark, { once: true, passive: true });
      window.addEventListener('load', () => { if (!touched && rvIsNarrow()) requestAnimationFrame(() => window.scrollTo(0, 0)); }, { once: true });
    }
  }
})();
