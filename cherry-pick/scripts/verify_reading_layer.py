#!/usr/bin/env python3
"""审阅工作台阅读层验收（v3.1 单一连续流版）。

核验真实 Chromium 浏览器中的布局、单一连续分析流、论文终图高亮边框/角标、辅助定位/高亮聚焦、
右侧完整原图与精确 Panel 联动、响应式窄屏抽屉、CSP 零报错及可选 WCAG 2 A/AA 检查。

用法：
  python verify_reading_layer.py 工作台.html [--orig 旧版.html] [--shots 截图目录] [--axe axe.min.js]
不绕过 CSP（axe 单独开 bypass 页面）。任一门禁失败即非零退出，结果 JSON 写到 截图目录/reading_layer_report.json。
依赖：playwright（chromium）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from playwright.sync_api import sync_playwright

VISIBLE_CONTROLS_JS = """() => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; };
  return [...document.querySelectorAll('button,select,a[href],summary')].filter(vis).length;
}"""

STATE_JS = """() => {
  const a = window.__reviewActive || {};
  const right = document.getElementById('review-reference-scroll');
  const ref = right ? right.querySelector('.am-panel') : null;
  const empty = document.getElementById('review-empty');
  const tut = document.getElementById('review-tutorial-card');
  const activeEl = [...document.querySelectorAll('.review-left .am-panel.review-active')].find(e => e.offsetParent !== null);
  const focusEl = document.getElementById('review-reference-focus');
  return {
    mode: a.mode || null,
    id: a.stepId || a.panelId || null,
    plotCode: a.plotCode || null,
    moduleId: a.moduleId || null,
    isMs: !!a.isManuscriptFig,
    figureId: a.figureId || null,
    ref: ref ? ref.id : null,
    refCode: ref ? ((ref.querySelector('.rv-code-r') || {}).textContent || null) : null,
    focusText: focusEl ? focusEl.innerText.trim() : '',
    empty: !!empty && !empty.hidden,
    tabs: document.getElementById('review-reference-tabs') ? document.getElementById('review-reference-tabs').children.length : 0,
    tut: tut ? (tut.hidden ? 'hidden' : tut.getAttribute('data-mode')) : null,
    activeCard: activeEl ? activeEl.id : null,
    stepbarCurrent: (document.querySelector('.review-stepbar [aria-current="true"]') || {}).textContent || null,
    hscroll: document.documentElement.scrollWidth > innerWidth + 1
  };
}"""

SIZES_JS = """() => {
  const fs = sel => { const e = [...document.querySelectorAll(sel)].find(x => x.offsetParent !== null); return e ? parseFloat(getComputedStyle(e).fontSize) : null; };
  return {
    title: fs('.review-title'),
    module: fs('.wt-module-banner h3'),
    h2: fs('.review-left .am-panel.review-active .am-panel-head h2') || fs('.review-left .am-panel-head h2'),
    body: fs('.review-left .am-md p'),
    lead: fs('.review-left strong.review-lead'),
    nav: fs('.review-nav button'),
    badge: fs('.wt-step-badge'),
    codeBadge: fs('.rv-code-badge'),
    msBadge: fs('.rv-ms-badge'),
    fig: fs('.review-left .am-figure figcaption')
  };
}"""


def wait_active(pg, want: str, timeout: int = 8000) -> bool:
    try:
        pg.wait_for_function(
            "(w) => (window.__reviewActive || {}).stepId === w || (window.__reviewActive || {}).panelId === w",
            arg=want,
            timeout=timeout,
        )
        pg.wait_for_timeout(30)
        return True
    except Exception:
        return False


def set_mode(pg, value: str) -> None:
    pg.evaluate(
        """(v) => {
          const s = document.querySelector('select[data-am="mode"]');
          if (!s) return;
          s.value = v;
          s.dispatchEvent(new Event('input', {bubbles: true}));
          s.dispatchEvent(new Event('change', {bubbles: true}));
        }""",
        value,
    )


def strip_runtime(html: str) -> str:
    html = re.sub(r"<style[^>]*>.*?</style>", "<style/>", html, flags=re.S)
    html = re.sub(r"<script(?![^>]*application/json)[^>]*>.*?</script>", "<script/>", html, flags=re.S)
    return re.sub(r"script-src [^;\"]*", "script-src X", html)


def extract_stream_steps(cfg: dict) -> list[tuple[dict, dict]]:
    """从原生 v3.1 config.stream 或旧版 walkthrough/projects 提取统一连续流步骤。"""
    if cfg.get("stream") and cfg["stream"].get("modules"):
        return [(m, s) for m in cfg["stream"]["modules"] for s in m.get("steps", [])]

    proj_list = cfg.get("projects") or []
    by_proj = {p["panel_id"]: p for p in proj_list}
    wt_mods = (cfg.get("walkthrough") or {}).get("modules") or []
    out: list[tuple[dict, dict]] = []
    linked_ids: set[str] = set()

    if wt_mods:
        for m in wt_mods:
            for s in m.get("steps", []):
                lp = by_proj.get(s.get("linked_panel_id"))
                if lp:
                    linked_ids.add(lp["panel_id"])
                step_copy = dict(s)
                step_copy["is_manuscript_fig"] = bool(s.get("is_manuscript_fig") or lp)
                if "matches" not in step_copy and lp:
                    step_copy["matches"] = lp.get("matches", [])
                out.append((m, step_copy))
        unlinked = [p for p in proj_list if p["panel_id"] not in linked_ids]
        if unlinked:
            extra_mod = {"module_id": "M_EXTRA", "why_this_tool": "", "tutorial_roadmap": [], "tutorial_links": []}
            for p in unlinked:
                out.append((extra_mod, {
                    "step_id": p["panel_id"],
                    "step_no": (p.get("label") or p["panel_id"]).split("·")[0].strip(),
                    "is_manuscript_fig": True,
                    "matches": p.get("matches", []),
                }))
    else:
        for p in proj_list:
            g = p.get("group", "fig1")
            mod = {"module_id": g, "why_this_tool": "", "tutorial_roadmap": [], "tutorial_links": []}
            out.append((mod, {
                "step_id": p["panel_id"],
                "step_no": (p.get("label") or p["panel_id"]).split("·")[0].strip(),
                "is_manuscript_fig": True,
                "matches": p.get("matches", []),
            }))
    return out


def has_tutorial_meta(mod: dict) -> bool:
    return bool(
        mod.get("why_this_tool")
        or mod.get("tutorial_roadmap")
        or mod.get("tutorial_links")
        or mod.get("workflow_chain")
        or mod.get("community_tip")
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("html")
    ap.add_argument("--orig")
    ap.add_argument("--shots", default="reading_layer_shots")
    ap.add_argument("--axe")
    a = ap.parse_args()

    out = Path(a.shots)
    out.mkdir(parents=True, exist_ok=True)
    url = Path(a.html).resolve().as_uri()
    raw_html = Path(a.html).read_text(encoding="utf-8")
    cfg = json.loads(re.search(r'<script id="review-config"[^>]*>(.*?)</script>', raw_html, re.S).group(1))
    stream = extract_stream_steps(cfg)
    ms_steps = [(m, s) for m, s in stream if s.get("is_manuscript_fig")]
    non_ms_steps = [(m, s) for m, s in stream if not s.get("is_manuscript_fig")]

    gates: dict[str, object] = {}
    fails: list[str] = []

    def gate(name: str, ok: bool, detail: object = None) -> None:
        gates[name] = {"ok": bool(ok), "detail": detail}
        if not ok:
            fails.append(name)

    if a.orig:
        same = strip_runtime(Path(a.orig).read_text(encoding="utf-8")) == strip_runtime(raw_html)
        gate("页面正文与图片（去掉样式/脚本后）逐字节一致", same)

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        errors: list[str] = []
        pg.on("console", lambda m: errors.append(m.text) if (m.type == "error" or re.match(r"\[review-v\d", m.text)) else None)
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        pg.add_init_script("document.addEventListener('securitypolicyviolation', e => console.error('CSP ' + e.violatedDirective));")
        pg.goto(url, wait_until="load", timeout=180000)
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(out / "01_unified_1440.png"))

        gate("首屏可见控件 ≤ 32", pg.evaluate(VISIBLE_CONTROLS_JS) <= 32, pg.evaluate(VISIBLE_CONTROLS_JS))

        # 1) 单一连续流验证：无双视图切换按钮，全部步骤同在一个可见流中
        unified_check = pg.evaluate(
            """(ids) => {
              const app = document.getElementById('review-app');
              const modeBtns = [...document.querySelectorAll('.review-mode-btn')].filter(e => e.offsetParent !== null);
              const missing = ids.filter(id => { const e = document.getElementById(id); return !e || e.offsetParent === null; });
              return { view: app ? app.getAttribute('data-view') : null, visibleModeBtns: modeBtns.length, missingVisibleCards: missing };
            }""",
            [s["step_id"] for _, s in stream],
        )
        gate(
            "左栏为单一连续分析流（无双视图切页割裂，全部卡片同流可见）",
            unified_check["view"] == "unified" and unified_check["visibleModeBtns"] == 0 and not unified_check["missingVisibleCards"],
            unified_check,
        )

        # 2) 论文终图高亮边框 + 专属角标验证
        if ms_steps:
            ms_check = pg.evaluate(
                """(msIds) => {
                  const bad = [];
                  for (const id of msIds) {
                    const el = document.getElementById(id);
                    if (!el) { bad.push({id, why: 'missing'}); continue; }
                    const hasClass = el.classList.contains('is-manuscript-fig');
                    const badge = el.querySelector('.rv-ms-badge');
                    const cs = getComputedStyle(el);
                    const btw = parseFloat(cs.borderTopWidth) || 0;
                    const blw = parseFloat(cs.borderLeftWidth) || 0;
                    if (!hasClass || !badge || !badge.textContent.trim() || btw < 0.9 || blw < 3.5) {
                      bad.push({id, hasClass, badge: badge ? badge.textContent : null, borderTopWidth: btw, borderLeftWidth: blw});
                    }
                  }
                  return bad;
                }""",
                [s["step_id"] for _, s in ms_steps],
            )
            gate(f"论文终图高亮边框与专属角标就位（{len(ms_steps)} 张）", not ms_check, ms_check)

            # 3) 顶栏「正图目录」与「只看正图 / 查看全部」过滤开关
            target_ms = ms_steps[-1][1]["step_id"]
            pg.locator(".review-ms-jump > summary").click()
            pg.wait_for_timeout(120)
            pg.screenshot(path=str(out / "01b_ms_jump_pop_1440.png"))
            pop_overflow = pg.evaluate(
                "(() => { const p = document.querySelector('.review-ms-jump-pop'); return p ? (p.scrollWidth > p.clientWidth + 1) : true; })()"
            )
            gate("「正图目录」下拉框无横向滚动条、标题完整折行", not pop_overflow, {"pop_overflow": pop_overflow})
            # 菜单打开时方向键不翻步
            before_key = pg.evaluate(STATE_JS)["id"]
            pg.keyboard.press("ArrowRight")
            pg.wait_for_timeout(150)
            blocked_by_jump = pg.evaluate(STATE_JS)["id"] == before_key
            pg.locator(f'.review-ms-jump-pop [data-stream-target="{target_ms}"]').click()
            jumped_ms = wait_active(pg, target_ms)
            jump_closed = not pg.evaluate("document.querySelector('.review-ms-jump').open")
            gate("「正图目录」可直达目标正图并关闭弹层（打开时拦截方向键）", blocked_by_jump and jumped_ms and jump_closed,
                 {"blocked": blocked_by_jump, "jumped": jumped_ms, "closed": jump_closed})

            # 只看正图 / 查看全部开关：开启后彻底隐藏过程图，按钮变为「查看全部」，关闭后恢复完整连续流
            focus_btn = pg.locator('[data-ms-focus="toggle"]')
            focus_btn.click()
            pg.wait_for_timeout(180)
            pg.screenshot(path=str(out / "02_only_manuscript_1440.png"))
            focus_state = pg.evaluate(
                """(spec) => {
                  const app = document.getElementById('review-app');
                  const btn = document.querySelector('[data-ms-focus="toggle"]');
                  const nonMs = spec.nonMsIds.map(id => {
                    const e = document.getElementById(id);
                    return { id, hidden: !e || e.offsetParent === null };
                  });
                  const ms = spec.msIds.map(id => {
                    const e = document.getElementById(id);
                    return { id, visible: !!e && e.offsetParent !== null };
                  });
                  return {
                    attr: app.getAttribute('data-ms-focus'),
                    pressed: btn.getAttribute('aria-pressed'),
                    label: btn.textContent.trim(),
                    nonMs,
                    ms
                  };
                }""",
                {"nonMsIds": [s["step_id"] for _, s in non_ms_steps[:4]], "msIds": [s["step_id"] for _, s in ms_steps[:4]]},
            )
            ok_focus = (
                focus_state["attr"] == "on"
                and focus_state["pressed"] == "true"
                and focus_state["label"] == "查看全部"
                and all(x["hidden"] for x in focus_state["nonMs"])
                and all(x["visible"] for x in focus_state["ms"])
            )
            focus_btn.click()
            pg.wait_for_timeout(150)
            restored = pg.evaluate(
                """(nonMsIds) => {
                  const app = document.getElementById('review-app');
                  const btn = document.querySelector('[data-ms-focus="toggle"]');
                  const allVisible = nonMsIds.every(id => { const e = document.getElementById(id); return !!e && e.offsetParent !== null; });
                  return { attr: app.getAttribute('data-ms-focus'), label: btn.textContent.trim(), allVisible };
                }""",
                [s["step_id"] for _, s in non_ms_steps[:4]],
            )
            gate(
                "「只看正图 / 查看全部」真正隐藏过程图并在关闭后恢复完整流",
                ok_focus and restored["attr"] == "off" and restored["label"] == "只看正图" and restored["allVisible"],
                {"on": focus_state, "off": restored},
            )

        # 2b) P# / P#-pre / R# / R#-Panel 独立简短编号可见性与互指检查（且无 DOM ID 冲突）
        code_check = pg.evaluate(
            r"""(spec) => {
              const allIds = [...document.querySelectorAll('[id]')].map(e => e.id);
              const dupIds = allIds.filter((id, idx) => allIds.indexOf(id) !== idx);
              const badLeft = [];
              const seenP = new Set();
              for (const item of spec) {
                const el = document.getElementById(item.step_id);
                if (!el) { badLeft.push({id: item.step_id, why: 'missing'}); continue; }
                const pb = el.querySelector('.rv-code-p');
                const ptxt = pb ? pb.textContent.trim() : '';
                if (!/^(?:图|P)\d+/.test(ptxt) || seenP.has(ptxt)) badLeft.push({id: item.step_id, ptxt});
                seenP.add(ptxt);
                if (item.draft_code) {
                  const pre = el.querySelector('.rv-code-p-pre');
                  if (!pre || pre.textContent.trim() !== item.draft_code) badLeft.push({id: item.step_id, wantPre: item.draft_code, gotPre: pre ? pre.textContent.trim() : null});
                }
                if (item.expect_refs.length > 0) {
                  const xb = el.querySelector('.rv-xref-badge');
                  const xtxt = xb ? xb.textContent.trim() : '';
                  for (const rc of item.expect_refs) {
                    if (!xtxt.includes(rc)) badLeft.push({id: item.step_id, wantXref: rc, gotXref: xtxt});
                  }
                }
              }
              return { dupIds, badLeft, pCount: seenP.size };
            }""",
            [
                {
                    "step_id": s["step_id"],
                    "draft_code": s.get("draft_code") or "",
                    "expect_refs": [m.get("ref_panel_code") or m.get("ref_code") for m in (s.get("matches") or []) if (m.get("ref_panel_code") or m.get("ref_code"))],
                }
                for _, s in stream
            ],
        )
        gate(
            f"左栏 P# / P#-pre 编号、对标 R#-Panel 互指与 DOM ID 零冲突（{code_check['pCount']} 张）",
            not code_check["dupIds"] and not code_check["badLeft"],
            code_check,
        )

        # 2c) 极简 PPT 汇报一句话（图内容 + 图意义）渲染核查
        ppt_steps = [s for _, s in stream if s.get("ppt_content") or s.get("ppt_takeaway")]
        if ppt_steps:
            ppt_check = pg.evaluate(
                """(items) => {
                  const bad = [];
                  for (const it of items) {
                    const el = document.getElementById(it.step_id);
                    const box = el ? el.querySelector('.rv-ppt-brief') : null;
                    if (!box) { bad.push({id: it.step_id, why: 'missing .rv-ppt-brief'}); continue; }
                    const c = box.querySelector('[data-ppt-field="ppt_content"]');
                    const t = box.querySelector('[data-ppt-field="ppt_takeaway"]');
                    if (it.want_c && (!c || !c.innerText.includes('图片内容'))) bad.push({id: it.step_id, why: 'missing ppt_content'});
                    if (it.want_t && (!t || !t.innerText.includes('图片意义'))) bad.push({id: it.step_id, why: 'missing ppt_takeaway'});
                  }
                  return bad;
                }""",
                [
                    {
                        "step_id": s["step_id"],
                        "want_c": bool(s.get("ppt_content")),
                        "want_t": bool(s.get("ppt_takeaway")),
                    }
                    for s in ppt_steps
                ],
            )
            gate(f"PPT 极简双句（图内容 / 图意义）渲染就位（{len(ppt_steps)} 张）", not ppt_check, ppt_check)

        # 4) 键盘 → 遍历全部连续流步骤
        pg.evaluate(f"location.hash = '{stream[0][1]['step_id']}'")
        wait_active(pg, stream[0][1]["step_id"])
        pg.evaluate("document.activeElement && document.activeElement.blur()")
        bad = []
        for i, (mod, s) in enumerate(stream):
            if i:
                pg.keyboard.press("ArrowRight")
                wait_active(pg, s["step_id"])
            st = pg.evaluate(STATE_JS)
            want_empty = len(s.get("matches") or []) == 0
            want_tut = "full" if has_tutorial_meta(mod) else "hidden"
            want_chip = s.get("code") or f"图{i + 1}"
            ok = st["mode"] == "unified" and st["id"] == s["step_id"] and st["activeCard"] == s["step_id"]
            ok = ok and st["isMs"] == bool(s.get("is_manuscript_fig"))
            ok = ok and st["tut"] == want_tut
            ok = ok and (st["stepbarCurrent"] or "").strip() == want_chip
            ok = ok and (st["plotCode"] == want_chip)
            if want_empty:
                ok = ok and st["empty"] and st["tabs"] == 0
            else:
                first_m = (s.get("matches") or [])[0]
                want_rc = first_m.get("ref_code") or (cfg.get("references", {}).get(first_m.get("ref_key"), {}) or {}).get("code")
                want_rpc = first_m.get("ref_panel_code") or want_rc
                ok = ok and (st["ref"] is not None and not st["empty"])
                if want_rc:
                    ok = ok and (st["refCode"] == want_rc)
                if want_rpc:
                    ok = ok and (want_rpc in st["focusText"])
            if not ok:
                bad.append({"step": s["step_id"], "state": st, "want_chip": want_chip, "want_tut": want_tut, "want_empty": want_empty})
        gate(f"键盘遍历连续流全部 {len(stream)} 步：P#/R# 编号、终图标、右栏整图与 R#-Panel 联动一致", not bad, bad[:5])

        # 5) 历史 alias_ids 锚点兼容（如 #panel-P1 自动解析到合并后的连续流步骤）
        alias_pairs = [(a_id, s["step_id"]) for _, s in stream for a_id in (s.get("alias_ids") or [])]
        if alias_pairs:
            bad_alias = []
            for a_id, target_sid in alias_pairs:
                pg.evaluate(f"location.hash = '{a_id}'")
                if not wait_active(pg, target_sid):
                    bad_alias.append({"alias": a_id, "want": target_sid, "got": pg.evaluate(STATE_JS)["id"]})
            gate(f"历史锚点别名（如 panel-P*）平滑跳转（{len(alias_pairs)} 处）", not bad_alias, bad_alias[:5])

        # 6) 真实点击步骤芯片与 ‹ ›；显示菜单打开时方向键不翻步
        mod0_id = stream[0][0]["module_id"]
        mod0 = [s for m, s in stream if m["module_id"] == mod0_id]
        pg.evaluate(f"location.hash = '{stream[0][1]['step_id']}'")
        wait_active(pg, stream[0][1]["step_id"])
        ok_click = True
        if len(mod0) > 1:
            pg.locator(f'.review-stepbar [data-step-target="{mod0[-1]["step_id"]}"]').click()
            ok_click &= wait_active(pg, mod0[-1]["step_id"])
            pg.locator('.review-stepbar .review-step-arrow').first.click()
            ok_click &= wait_active(pg, mod0[-2]["step_id"])
            focus_kept = pg.evaluate("document.activeElement && document.activeElement.closest('.review-stepbar') !== null")
        else:
            focus_kept = True
        pg.evaluate(f"location.hash = '{stream[0][1]['step_id']}'")
        wait_active(pg, stream[0][1]["step_id"])
        first_prev_disabled = pg.evaluate("document.querySelector('.review-stepbar .review-step-arrow').disabled")
        gate("步骤芯片与 ‹ › 真实点击可用、焦点留在步骤条、首步 ‹ 禁用", ok_click and focus_kept and first_prev_disabled,
             {"click": ok_click, "focus": focus_kept, "prev_disabled": first_prev_disabled})

        pg.locator(".review-display > summary").click()
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(200)
        still = pg.evaluate(STATE_JS)["id"] == stream[0][1]["step_id"]
        pg.keyboard.press("Escape")
        gate("显示菜单打开时方向键不翻步", still)

        # 7) 可选 am 评论、标注、回复与多主题门禁（仅页面含 am 运行时才执行）
        has_am_remark = pg.locator('[data-am="remark"]').count() > 0
        if has_am_remark:
            lead_step = stream[0][1]["step_id"]
            try:
                pg.evaluate(f"location.hash = '{lead_step}'")
                wait_active(pg, lead_step)
                # 7a) 卡片级评论按钮（.am-comment-btn）与输入
                comment_cnt = pg.locator(f'#{lead_step} .am-comment-btn').count()
                ok_comment = False
                if comment_cnt > 0:
                    pg.locator(f'#{lead_step} .am-comment-btn').first.click()
                    pg.wait_for_timeout(120)
                    ta = pg.locator(f'#{lead_step} .am-comment textarea').first
                    ta.fill("VERIFY-CARD-COMMENT")
                    ta.dispatch_event("input")
                    pg.wait_for_timeout(120)
                    ok_comment = pg.locator(f'#{lead_step} .am-comment-btn.am-comment-btn--on').count() > 0
                gate("am 卡片评论按钮可用并点亮已评状态", ok_comment, {"comment_cnt": comment_cnt, "ok_comment": ok_comment})

                # 7b) 段落级标注（含段首加粗段落）且刷新保留
                pg.click('[data-am="remark"]')
                pg.wait_for_timeout(120)
                status_vis = pg.locator('.review-remark-status:not([hidden])').count() > 0
                target_p = pg.locator(f'#{lead_step} .am-md p:has(strong.review-lead)').first
                if target_p.count() == 0:
                    target_p = pg.locator(f'#{lead_step} .am-md p').first
                target_p.click()
                pg.wait_for_timeout(200)
                pg.locator('.am-remark-pop .am-remark-kind').first.click()
                pg.locator('.am-remark-pop textarea').fill('VERIFY-RELOAD')
                pg.keyboard.press("Control+Enter")
                pg.wait_for_timeout(300)
                n_before = pg.evaluate("document.querySelectorAll('.am-mark').length")
                # 7c) 一键回复对话框包含卡片评论与段落标注
                ok_reply = False
                if pg.locator('[data-am="reply"]').count() > 0:
                    pg.click('[data-am="reply"]')
                    pg.wait_for_timeout(200)
                    reply_txt = pg.evaluate(
                        "(() => { const d = document.querySelector('dialog[open]'); return d ? d.innerText : ''; })()"
                    )
                    ok_reply = ("VERIFY-CARD-COMMENT" in reply_txt) or ("VERIFY-RELOAD" in reply_txt)
                    pg.keyboard.press("Escape")
                    pg.wait_for_timeout(120)
                gate("am 一键回复汇总弹窗可打开并汇总评论/标注", ok_reply, {"ok_reply": ok_reply})

                pg.reload(wait_until="load")
                pg.wait_for_timeout(600)
                n_after = pg.evaluate("document.querySelectorAll('.am-mark').length")
                gate("段首段落的 am 标注刷新后仍在（含底栏状态条）", status_vis and n_before >= 1 and n_after == n_before, [status_vis, n_before, n_after])
            except Exception as e:
                gate("am 评论/标注/回复交互验收", False, f"操作失败：{e}"[:300])
            pg.evaluate("localStorage.clear()")
            pg.reload(wait_until="load")
            pg.wait_for_timeout(400)

        # 8) 字号阶梯在 A−/A+ 极值下仍单调
        mono = {}
        for sc in ("0.8", "1", "1.5"):
            pg.evaluate(f"document.documentElement.style.setProperty('--am-scale', '{sc}')")
            pg.wait_for_timeout(120)
            z = pg.evaluate(SIZES_JS)
            ladder = [z[k] for k in ("title", "module", "h2", "body") if z[k] is not None]
            minor = [z[k] for k in ("nav", "badge", "codeBadge", "msBadge", "fig") if z[k] is not None]
            okm = all(x > y for x, y in zip(ladder, ladder[1:])) and (z["body"] is None or z["body"] >= max(minor, default=0))
            okm = okm and (z["lead"] is None or z["body"] is None or z["lead"] >= z["body"]) and (z["fig"] is None or z["fig"] >= 10.5)
            mono[sc] = {"ok": okm, **z}
        pg.evaluate("document.documentElement.style.removeProperty('--am-scale')")
        gate("A−/A+ 极值（0.8/1/1.5）下字号阶梯单调、图注 ≥ 10.5px", all(v["ok"] for v in mono.values()), mono)

        # 8b) 双栏网格与步骤芯片条零越界（遍历全部逻辑节点 × 52%/30% 分栏 × 1.0/1.5 字号）
        unique_node_steps: list[tuple[str, str]] = []
        seen_mods: set[str] = set()
        for mod, s in stream:
            mid = mod.get("module_id", "")
            if mid not in seen_mods:
                seen_mods.add(mid)
                unique_node_steps.append((mid, s["step_id"]))
        orig_layout = pg.evaluate(
            """() => {
              const cols = document.querySelector('.review-columns');
              return {
                split: cols ? cols.style.getPropertyValue('--rv-split') : '',
                scale: document.documentElement.style.getPropertyValue('--am-scale')
              };
            }"""
        )
        overflow_bad = []
        for mid, sid in unique_node_steps:
            pg.evaluate(f"location.hash = '{sid}'")
            wait_active(pg, sid)
            for sp in ("52%", "30%"):
                for sc in ("1", "1.5"):
                    res = pg.evaluate(
                        """([sp, sc]) => {
                          const cols = document.querySelector('.review-columns');
                          const leftCol = document.querySelector('.review-column:not(.review-right-col)');
                          const rightCol = document.querySelector('.review-right-col') || (cols ? cols.querySelectorAll(':scope > .review-column')[1] : null);
                          const splitter = document.querySelector('.review-splitter');
                          const leftTitle = leftCol ? leftCol.querySelector('.review-column-title') : null;
                          const leftScroll = document.getElementById('review-left');
                          if (!cols || !leftCol || !rightCol || !splitter || !leftTitle || !leftScroll) {
                            return { ok: false, why: 'missing layout element' };
                          }
                          cols.style.setProperty('--rv-split', sp);
                          document.documentElement.style.setProperty('--am-scale', sc);
                          void leftCol.offsetWidth;
                          void rightCol.offsetWidth;
                          const spR = splitter.getBoundingClientRect();
                          const lcR = leftCol.getBoundingClientRect();
                          const ltR = leftTitle.getBoundingClientRect();
                          const lsR = leftScroll.getBoundingClientRect();
                          const arrows = [...leftTitle.querySelectorAll('.review-step-arrow')].map(el => el.getBoundingClientRect());
                          const arrowsInTitle = arrows.length === 2 && arrows.every(r =>
                            r.left >= ltR.left - 1 && r.right <= ltR.right + 1 &&
                            r.top >= ltR.top - 1 && r.bottom <= ltR.bottom + 1
                          );
                          const checks = {
                            leftColNoX: leftCol.scrollWidth <= leftCol.clientWidth + 1,
                            rightColNoX: rightCol.scrollWidth <= rightCol.clientWidth + 1,
                            leftColBound: lcR.right <= spR.left + 1,
                            leftTitleBound: ltR.right <= spR.left + 1,
                            leftScrollBound: lsR.right <= spR.left + 1,
                            leftScrollNoX: leftScroll.scrollWidth <= leftScroll.clientWidth + 1,
                            arrowsInTitle
                          };
                          const ok = Object.values(checks).every(Boolean);
                          return {
                            ok,
                            checks,
                            metrics: {
                              leftColSW: leftCol.scrollWidth, leftColCW: leftCol.clientWidth,
                              rightColSW: rightCol.scrollWidth, rightColCW: rightCol.clientWidth,
                              leftScrollSW: leftScroll.scrollWidth, leftScrollCW: leftScroll.clientWidth,
                              lcRight: Math.round(lcR.right * 10) / 10,
                              ltRight: Math.round(ltR.right * 10) / 10,
                              lsRight: Math.round(lsR.right * 10) / 10,
                              spLeft: Math.round(spR.left * 10) / 10
                            }
                          };
                        }""",
                        [sp, sc],
                    )
                    if not res["ok"]:
                        overflow_bad.append({"module": mid, "step": sid, "split": sp, "scale": sc, **res})
        pg.evaluate(
            """(orig) => {
              const cols = document.querySelector('.review-columns');
              if (cols) {
                if (orig.split) cols.style.setProperty('--rv-split', orig.split);
                else cols.style.removeProperty('--rv-split');
              }
              if (orig.scale) document.documentElement.style.setProperty('--am-scale', orig.scale);
              else document.documentElement.style.removeProperty('--am-scale');
            }""",
            orig_layout,
        )
        pg.wait_for_timeout(80)
        gate(
            "双栏网格与步骤芯片条零越界（遍历全节点 × 52%/30% 分栏 × 1.0/1.5 字号）",
            not overflow_bad,
            overflow_bad[:6],
        )

        # 9) 滚动同步：左栏滚动 → 右栏跟随
        if len(stream) >= 2:
            target = stream[-1][1]["step_id"]
            pg.evaluate(
                f"""() => {{
                  const l = document.getElementById('review-left');
                  const n = document.getElementById('{target}');
                  l.scrollTop += n.getBoundingClientRect().top - l.getBoundingClientRect().top + 4;
                }}"""
            )
            pg.wait_for_timeout(350)
            gate("左栏滚动 → 右栏跟随", pg.evaluate(STATE_JS)["id"] == target, pg.evaluate(STATE_JS)["id"])

        # 10) 显示菜单 + 暗色模式
        pg.locator(".review-display > summary").click()
        pg.wait_for_timeout(120)
        pg.screenshot(path=str(out / "03_display_menu.png"))
        set_mode(pg, "dark")
        pg.wait_for_timeout(180)
        dark = pg.evaluate("document.documentElement.getAttribute('data-mode')")
        pg.keyboard.press("Escape")
        closed = not pg.evaluate("document.querySelector('.review-display').open")
        gate("显示菜单可切暗色、Esc 关闭", dark == "dark" and closed, {"mode": dark, "closed": closed})
        pg.screenshot(path=str(out / "04_unified_dark.png"))
        bg = pg.evaluate("getComputedStyle(document.querySelector('.review-masthead')).backgroundColor")
        gate("暗色下顶栏非浅色底", bg not in ("rgb(255, 253, 248)", "rgb(255, 255, 255)"), bg)
        set_mode(pg, "light")

        # 11) 分隔条拖动并记忆
        box = pg.locator(".review-splitter").bounding_box()
        pg.mouse.move(box["x"] + 3, box["y"] + 200)
        pg.mouse.down()
        pg.mouse.move(box["x"] - 260, box["y"] + 200, steps=6)
        pg.mouse.up()
        pg.wait_for_timeout(200)
        split = pg.evaluate("document.querySelector('.review-columns').style.getPropertyValue('--rv-split')")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(300)
        split2 = pg.evaluate("document.querySelector('.review-columns').style.getPropertyValue('--rv-split')")
        gate(
            "分隔条拖动生效且刷新后保留（30–70%）",
            bool(split) and split == split2 and abs(float(split.rstrip("%")) - 52) > 3 and 30 <= float(split.rstrip("%")) <= 70,
            [split, split2],
        )
        pg.evaluate("localStorage.removeItem('review-split-v2')")

        # 12) 坏锚点不崩 + hashchange
        fresh = b.new_page(viewport={"width": 1440, "height": 900})
        ferr: list[str] = []
        fresh.on("pageerror", lambda e: ferr.append(str(e)))
        fresh.goto(url + "#%E0%A4%A", wait_until="load", timeout=180000)
        fresh.wait_for_timeout(300)
        booted = fresh.evaluate("!!window.__reviewActive")
        tgt_hash = stream[min(2, len(stream) - 1)][1]["step_id"]
        fresh.evaluate(f"location.hash = '{tgt_hash}'")
        jumped = wait_active(fresh, tgt_hash)
        fresh.close()
        gate("首次加载坏锚点不崩、改锚点可跳", booted and jumped and not ferr, {"booted": booted, "jumped": jumped, "err": ferr[:2]})

        # 13) 窄屏 390：整页单一滚动 + 底部抽屉
        NARROW_JS = """() => {
          const app = document.getElementById('review-app');
          const scrollers = [...app.querySelectorAll('*')].filter(e => { const cs = getComputedStyle(e);
            return /(auto|scroll)/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 2 && e.getClientRects().length && cs.visibility !== 'hidden'; })
            .map(e => e.id || e.className);
          const bar = document.querySelector('.review-sheet-bar');
          const nav = document.querySelector('.review-nav');
          const lt = document.querySelector('.review-column:not(.review-right-col) .review-column-title');
          const a = window.__reviewActive || {};
          const cur = document.getElementById(a.stepId || a.panelId);
          const rr = document.querySelector('.review-right');
          return {
            y: scrollY, scrollers, sheet: app.getAttribute('data-rv-sheet'), id: a.stepId || a.panelId,
            bar: bar ? bar.innerText.replace(/\\s+/g, ' ') : null,
            barVisible: !!bar && bar.getBoundingClientRect().height > 0,
            expanded: bar ? bar.getAttribute('aria-expanded') : null,
            stickyBottom: Math.max(nav ? nav.getBoundingClientRect().bottom : 0, lt ? lt.getBoundingClientRect().bottom : 0),
            curTop: cur ? cur.getBoundingClientRect().top : null,
            ae: document.activeElement ? (document.activeElement.className || document.activeElement.tagName) : null,
            leftInert: !!document.querySelector('.review-column:not(.review-right-col)[inert]'),
            locked: getComputedStyle(document.documentElement).overflowY === 'hidden',
            sheetHOverflow: rr ? rr.scrollWidth > rr.clientWidth + 1 : null,
            hscroll: document.documentElement.scrollWidth > innerWidth + 1
          };
        }"""
        nerr: list[str] = []
        try:
            nw = b.new_page(viewport={"width": 390, "height": 844})
            nw.set_default_timeout(8000)
            nw.on("console", lambda m: nerr.append(m.text) if (m.type == "error" or re.match(r"\[review-v\d", m.text)) else None)
            nw.on("pageerror", lambda e: nerr.append("pageerror: " + str(e)))
            nw.goto(url, wait_until="load", timeout=180000)
            nw.wait_for_timeout(500)
            n0 = nw.evaluate(NARROW_JS)
            nw.screenshot(path=str(out / "06_narrow_390_top.png"))
            gate("390 首屏停在页顶、除整页外无可滚动容器、底栏可见",
                 n0["y"] == 0 and not n0["scrollers"] and n0["barVisible"] and n0["sheet"] == "closed" and not n0["hscroll"], n0)

            nw.locator(".review-sheet-bar").click()
            nw.wait_for_timeout(300)
            n3 = nw.evaluate(NARROW_JS)
            nw.screenshot(path=str(out / "07_narrow_390_sheet.png"))
            nw.keyboard.press("Escape")
            nw.wait_for_timeout(250)
            n4 = nw.evaluate(NARROW_JS)
            ok_sheet = (
                n3["sheet"] == "open" and n3["expanded"] == "true" and n3["leftInert"] and n3["locked"]
                and not n3["sheetHOverflow"] and n4["sheet"] == "closed" and not n4["leftInert"] and not n4["locked"]
            )
            gate("390 抽屉开合：锁定整页/inert/Esc/无横向溢出", ok_sheet, {"open": n3, "esc": n4})

            nw.locator(".review-sheet-bar").click()
            nw.wait_for_timeout(250)
            nw.set_viewport_size({"width": 1440, "height": 900})
            nw.wait_for_timeout(350)
            wide = nw.evaluate("(() => ({ sheet: document.getElementById('review-app').getAttribute('data-rv-sheet'), inert: document.querySelectorAll('[inert]').length, leftScrolls: getComputedStyle(document.getElementById('review-left')).overflowY, bar: getComputedStyle(document.querySelector('.review-sheet-bar')).display }))()")
            gate("窄屏 → 宽屏：抽屉关闭、无残留 inert、左栏恢复独立滚动",
                 wide["sheet"] == "closed" and wide["inert"] == 0 and wide["leftScrolls"] in ("auto", "scroll") and wide["bar"] == "none", wide)
            nw.close()
        except Exception as e:
            gate("390 窄屏单一滚动 + 底部抽屉", False, f"操作失败：{e}"[:300])
        errors.extend(nerr)

        # 14) 各宽度无横向溢出 + 390 显示弹层在屏内
        widths = {}
        for w, h in [(1920, 1080), (1280, 800), (1100, 800), (390, 844)]:
            pg.set_viewport_size({"width": w, "height": h})
            pg.wait_for_timeout(200)
            widths[w] = pg.evaluate(STATE_JS)["hscroll"]
            if w == 390:
                pg.locator(".review-display > summary").click()
                pg.wait_for_timeout(150)
                r = pg.evaluate("(() => { const r = document.querySelector('.review-display-pop').getBoundingClientRect(); return [r.left, r.right]; })()")
                pg.keyboard.press("Escape")
                gate("390 宽「显示」弹层完整落在屏内", r[0] >= 0 and r[1] <= 390, r)
        gate("1920/1280/1100/390 无横向溢出", not any(widths.values()), widths)
        gate("全程无控制台错误/CSP 拦截", not errors, errors[:8])

        # 15) 可选 axe WCAG 2 A/AA 检查
        if a.axe:
            ctx = b.new_context(bypass_csp=True, viewport={"width": 1440, "height": 900})
            ap2 = ctx.new_page()
            ap2.goto(url, wait_until="load", timeout=180000)
            ap2.add_script_tag(path=a.axe)
            axe_js = """async () => (await axe.run(document.getElementById('review-app'),
                {runOnly:{type:'tag',values:['wcag2a','wcag2aa']}})).violations.map(v => v.id + '×' + v.nodes.length + ' ' + v.nodes.slice(0,3).map(n => n.target.join(' ') + ' ' + (n.any[0]||{}).message).join(' | '))"""
            res = {}
            for mode in ("light", "dark"):
                ap2.evaluate(f"document.documentElement.setAttribute('data-mode','{mode}')")
                ap2.wait_for_timeout(150)
                res[f"{mode}_unified"] = ap2.evaluate(axe_js)
            ap2.set_viewport_size({"width": 390, "height": 844})
            ap2.wait_for_timeout(250)
            ap2.evaluate("document.documentElement.setAttribute('data-mode','light')")
            res["narrow_bar"] = ap2.evaluate(axe_js)
            if ap2.locator(".review-sheet-bar").is_visible():
                ap2.locator(".review-sheet-bar").click()
                ap2.wait_for_timeout(300)
                res["narrow_sheet_open"] = ap2.evaluate(axe_js)
            gate("axe WCAG 2 A/AA 违规（亮/暗 × 连续流 + 390 底栏/抽屉）", all(not v for v in res.values()), res)
        b.close()

    report = {"file": a.html, "gates": gates, "failed": fails}
    (out / "reading_layer_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in gates.items():
        print(("PASS " if v["ok"] else "FAIL ") + k + ("" if v["ok"] else f"  -> {json.dumps(v['detail'], ensure_ascii=False)[:600]}"))
    print("READING_LAYER_PASSED" if not fails else f"READING_LAYER_FAILED ({len(fails)})")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
