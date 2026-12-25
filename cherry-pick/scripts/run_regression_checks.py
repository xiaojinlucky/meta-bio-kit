#!/usr/bin/env python3
"""Run the 28 historical-failure regression cases against cherry-pick (stdlib only)."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

TINY_PNG_A = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
)

SKILL_ROOT = Path(__file__).resolve().parent.parent
CASES_PATH = SKILL_ROOT / "references" / "regression-cases.json"
SCRIPTS_DIR = SKILL_ROOT / "scripts"

sys.path.insert(0, str(SCRIPTS_DIR))
from check_plot_spec import validate_plot_spec  # noqa: E402


def run_case(case: dict) -> tuple[bool, str]:
    kind = case["kind"]
    if kind == "plot_spec":
        res = validate_plot_spec(case["spec"])
        exp_gate = case["expected_gate"]
        if res["gate"] != exp_gate:
            return False, f"expected gate={exp_gate}, got {res['gate']} (blocks={res['blocks']})"
        exp_rule = case.get("expected_rule")
        if exp_rule:
            hit_rules = {b["rule"] for b in res["blocks"]}
            if exp_rule not in hit_rules:
                return False, f"expected rule '{exp_rule}' in {sorted(hit_rules)}"
        return True, f"gate={res['gate']} rules={[b['rule'] for b in res['blocks']]}"

    if kind == "doc_guard":
        target = SKILL_ROOT / case["target_file"]
        text = target.read_text(encoding="utf-8")
        missing = [kw for kw in case["must_contain_all"] if kw not in text]
        if missing:
            return False, f"missing in {case['target_file']}: {missing}"
        return True, f"all {len(case['must_contain_all'])} rule guards present in {case['target_file']}"

    if kind == "code_lint":
        with tempfile.TemporaryDirectory() as td:
            code_file = Path(td) / "bad_plot.R"
            code_file.write_text(case["code_snippet"], encoding="utf-8")
            dummy_pdf = Path(td) / "missing.pdf"
            p = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "lint_figure_pdf.py"), str(dummy_pdf), "--code", str(code_file)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            out = p.stdout + "\n" + p.stderr
            blocked = (p.returncode != 0) or ("BLOCK" in out) or ("showtext" in out)
            if bool(case["expected_block"]) != blocked:
                return False, f"expected_block={case['expected_block']}, got rc={p.returncode}, out={out[:200]}"
            return True, f"lint intercepted bad code (rc={p.returncode})"

    if kind == "workbench_e2e":
        with tempfile.TemporaryDirectory() as td:
            wb_dir = Path(td) / "wb"
            out_html = Path(td) / "review.html"
            out_standalone = Path(td) / "review_standalone.html"
            p1 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--init", str(wb_dir)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p1.returncode != 0:
                return False, f"init failed: {p1.stderr}"
            # 1) 默认 auto 外壳（有 am.mjs 时自动启用原生评论/标注/回复，无则自动降级 standalone）
            p2 = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_workbench.py"),
                    "--config",
                    str(wb_dir / "workbench.json"),
                    "--out",
                    str(out_html),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p2.returncode != 0:
                return False, f"build failed: {p2.stderr}"
            p3 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "check_public_config.py"), str(out_html)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p3.returncode != 0:
                return False, f"check_public_config failed: {p3.stdout} {p3.stderr}"
            html_text = out_html.read_text(encoding="utf-8")
            if 'data-plot-code="图1"' not in html_text or 'data-plot-code="图2"' not in html_text:
                return False, "missing 图1/图2 plot codes in built HTML"
            if "正图" not in html_text or "过程图" not in html_text:
                return False, "missing explicit manuscript/process role badges in built HTML"
            if 'class="rv-ppt-brief"' not in html_text or "图片内容" not in html_text or "图片意义" not in html_text:
                return False, "missing concise PPT content/takeaway brief block in built HTML"
            # 2) 纯 Python standalone 降级验证
            p4 = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_workbench.py"),
                    "--config",
                    str(wb_dir / "workbench.json"),
                    "--out",
                    str(out_standalone),
                    "--shell",
                    "standalone",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p4.returncode != 0:
                return False, f"standalone fallback build failed: {p4.stderr}"
            # 3) 全终图误标护栏：4/4 全部标为 manuscript 时必须报错拦截
            bad_cfg_path = Path(td) / "all_ms.json"
            bad_cfg = json.loads((wb_dir / "workbench.json").read_text(encoding="utf-8"))
            bad_cfg["nodes"][0]["steps"] = [
                {
                    "step_id": f"panel-P{i}",
                    "code": f"P{i}",
                    "step_no": f"步骤 1.{i}",
                    "title": f"全终图测试 {i}",
                    "card_role": "manuscript",
                    "figure_id": f"Figure 1{chr(64 + i)}",
                    "matches": [],
                }
                for i in range(1, 5)
            ]
            bad_cfg_path.write_text(json.dumps(bad_cfg, ensure_ascii=False), encoding="utf-8")
            p5 = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_workbench.py"),
                    "--config",
                    str(bad_cfg_path),
                    "--out",
                    str(Path(td) / "blocked.html"),
                    "--shell",
                    "standalone",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p5.returncode == 0:
                return False, "all-manuscript guard failed to block 4/4 all-manuscript config"
            return True, f"E2E auto+standalone build, role badges & all-manuscript guard passed ({p2.stdout.strip()})"

    if kind == "bio_meaning_depth_guard":
        with tempfile.TemporaryDirectory() as td:
            wb_dir = Path(td) / "wb"
            out_ok = Path(td) / "bio_ok.html"
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--init", str(wb_dir)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            cfg_path = wb_dir / "workbench.json"
            p_ok = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(cfg_path), "--out", str(out_ok), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p_ok.returncode != 0:
                return False, f"default structured bio_meaning build failed: {p_ok.stderr[:220]}"
            html_ok = out_ok.read_text(encoding="utf-8")
            for needle in ('data-bio-mode="structured"', "核心意义与主线作用", "核心意义", "筛选定位", "排除干扰", "主线作用"):
                if needle not in html_ok:
                    return False, f"missing structured bio_meaning element {needle}"

            base_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            c_miss = json.loads(json.dumps(base_cfg))
            c_miss["nodes"][0]["steps"][0].pop("bio_meaning", None)
            p_miss_f = Path(td) / "miss.json"
            p_miss_f.write_text(json.dumps(c_miss, ensure_ascii=False), encoding="utf-8")
            p1 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(p_miss_f), "--out", str(Path(td) / "m.html"), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p1.returncode == 0 or "MISSING_BIO_MEANING" not in (p1.stdout + p1.stderr):
                return False, f"default build failed to block missing bio_meaning: rc={p1.returncode}"

            c_inc = json.loads(json.dumps(base_cfg))
            c_inc["nodes"][0]["steps"][0]["bio_meaning"] = {"meaning": "这里只写了科学结论，但完全没写这张图在主线里起到什么作用。"}
            p_inc_f = Path(td) / "inc.json"
            p_inc_f.write_text(json.dumps(c_inc, ensure_ascii=False), encoding="utf-8")
            p2 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(p_inc_f), "--out", str(Path(td) / "i.html"), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p2.returncode == 0 or "INCOMPLETE_BIO_MEANING" not in (p2.stdout + p2.stderr):
                return False, f"failed to block missing mainline_role: rc={p2.returncode}"

            c_sh = json.loads(json.dumps(base_cfg))
            c_sh["nodes"][0]["steps"][0]["bio_meaning"] = "本图展示了各阶段不同亚群的表达差异热图，颜色越红表示表达量越高，用于后续分析。"
            p_sh_f = Path(td) / "sh.json"
            p_sh_f.write_text(json.dumps(c_sh, ensure_ascii=False), encoding="utf-8")
            p3 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(p_sh_f), "--out", str(Path(td) / "s.html"), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p3.returncode == 0 or "SHALLOW_BIO_MEANING" not in (p3.stdout + p3.stderr):
                return False, f"failed to block shallow plot-recap bio_meaning: rc={p3.returncode}"
            return True, "universal 2+1 bio_meaning gate verified (optional rules_out + custom label + anti-shallow)"

    if kind == "progressive_disclosure_guard":
        with tempfile.TemporaryDirectory() as td:
            wb_dir = Path(td) / "wb"
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--init", str(wb_dir)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            img1 = wb_dir / "previews" / "fig1.png"
            img1.write_bytes(TINY_PNG_A)
            cfg_path = wb_dir / "workbench.json"
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg["ui"]["overview"] = {
                "summary": "本工作台串联四个核心逻辑节点与四组补充验证，用于快速定位主线因果。节点 1 通过全大类筛选锁定核心谱系；节点 2 检验关键通讯轴；节点 3 验证独立表观开放轨迹与跨样本耦合；节点 4 在多中心独立队列验证预后价值与风险分层。",
                "items": [
                    "逻辑节点 1（图1至图8）：全大类筛选锁定核心谱系",
                    "逻辑节点 2（图9至图12）：跨阶段通讯与受体定位",
                ],
            }
            st0 = cfg["nodes"][0]["steps"][0]
            st0["image"] = "previews/fig1.png"
            st0["observation"] = (
                "独立表观活性与谱系分工高度呼应：① 右块 12 个经典命运位点确认精细注释保真度，亚群A 开放 Marker1，亚群B 开放 Marker2；"
                "② 左块 7 个候选靶点分工清晰，GeneX 总开放率 69.1%，GeneY 于亚群C 达峰 93.0%，GeneZ 于亚群B 达峰 85.8%。"
            )
            st0["caution"] = (
                "边界披露：① 本图基于基因体与启动子开放活性量化，而非原始调控峰差异检验；"
                "② 部分候选靶点共表达比例有限，此处反映表观开放格局而非单靶点独立功能证明；"
                "③ 全谱系泛指标高于非目标谱系，确证高纯度归属。"
            )
            cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            out_html = Path(td) / "pd.html"
            p = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(cfg_path), "--out", str(out_html), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p.returncode != 0:
                return False, f"progressive disclosure build failed: {p.stderr[:220]}"
            h = out_html.read_text(encoding="utf-8")
            for needle in (
                'class="wt-overview-title"',
                'class="rv-detail-drawer wt-overview-more"',
                'class="wt-overview-list"',
                'class="wt-ov-label"',
                'class="rv-kv-strip"',
                'class="rv-flow-strip"',
                'class="rv-scan-list"',
                'class="rv-detail-drawer rv-detail-caution"',
                "详细数据",
                "背景说明",
            ):
                if needle not in h:
                    return False, f"missing progressive disclosure element {needle}"
            if '<div class="wt-overview-banner"><strong>' in h:
                return False, "overview summary still wrapped in solid bold <strong>"
            if h.index('<figure class="am-figure">') > h.index('class="rv-evidence-block"'):
                return False, "figure must appear before detailed evidence block"
            return True, "3-layer progressive disclosure, overview auto-fold, ①②③ list chunking & figure-first layout verified"

    if kind == "ai_copy_smell_guard":
        with tempfile.TemporaryDirectory() as td:
            wb_dir = Path(td) / "wb"
            out_ok = Path(td) / "clean_copy.html"
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--init", str(wb_dir)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            cfg_path = wb_dir / "workbench.json"
            p_ok = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(cfg_path), "--out", str(out_ok), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p_ok.returncode != 0:
                return False, f"clean starter copy failed: {p_ok.stderr[:220]}"
            h_ok = out_ok.read_text(encoding="utf-8")
            for needle in ("章节", "分析目的", "下一步", "分析方法", "当前看", "文献原图"):
                if needle not in h_ok:
                    return False, f"missing refined panel label {needle}"

            bad_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            bad_cfg["nodes"][0]["nav_label"] = "柱 1：受体门控筛选"
            bad_cfg["nodes"][0]["steps"][0]["method_note"] = "按单细胞聚类粒度 0.5 划分亚群"
            bad_path = Path(td) / "bad_copy.json"
            bad_path.write_text(json.dumps(bad_cfg, ensure_ascii=False), encoding="utf-8")
            p_bad = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(bad_path), "--out", str(Path(td) / "bad.html"), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            err = p_bad.stdout + "\n" + p_bad.stderr
            if "AI_COPY_SMELL" not in err or "柱 1" not in err or "受体门控" not in err or "粒度" not in err:
                return False, f"failed to warn on translationese/AI copy smells: {err[:260]}"
            return True, "refined 2-4 char panel labels verified & AI_COPY_SMELL warned on 柱/门控/粒度"

    if kind == "plot_legend_hard_gate":
        import importlib.util

        lint_path = SCRIPTS_DIR / "lint_figure_pdf.py"
        spec_mod = importlib.util.spec_from_file_location("lint_figure_pdf_test", lint_path)
        assert spec_mod is not None and spec_mod.loader is not None
        lint_mod = importlib.util.module_from_spec(spec_mod)
        spec_mod.loader.exec_module(lint_mod)

        with tempfile.TemporaryDirectory() as td:
            bad_code = Path(td) / "bad_plot.R"
            bad_code.write_text(
                'p <- ggplot(df, aes(avg_log2FC, pct)) +\n'
                '  labs(y = "Factor loading (mean +/- SE)", color = "Stage 2 tissue source") +\n'
                '  scale_color_manual(labels = c("KO + expr + regulon", "Positive (3/3)"))\n',
                encoding="utf-8",
            )
            bad_blocks, _ = lint_mod.lint_source(bad_code)
            if not any(b["rule"] == "code_no_nonstandard_plot_legend_or_axis_text" for b in bad_blocks):
                return False, f"lint_source failed to block bad plot legend/axis code: {bad_blocks}"

            good_code = Path(td) / "good_plot.R"
            good_code.write_text(
                'p <- ggplot(df, aes(avg_log2FC, pct)) +\n'
                '  labs(y = "Proportion (%)", color = "Cell type") +\n'
                '  scale_color_manual(labels = c("CD4+ T cells", "Average expression", "Other cells"))\n',
                encoding="utf-8",
            )
            good_blocks, _ = lint_mod.lint_source(good_code)
            if any(b["rule"] == "code_no_nonstandard_plot_legend_or_axis_text" for b in good_blocks):
                return False, f"lint_source false-positived clean CNS plot code: {good_blocks}"

            pdf_note = "source verified"
            try:
                import pymupdf as fitz  # type: ignore
            except ImportError:
                fitz = None
            if fitz is not None:
                bad_pdf = Path(td) / "bad.pdf"
                doc = fitz.open()
                page = doc.new_page(width=320, height=220)
                page.insert_text((20, 40), "KO + expr + regulon", fontsize=9, fontname="helv")
                page.insert_text((20, 70), "Fraction of cells (%)", fontsize=9, fontname="helv")
                page.insert_text((20, 100), "Mean", fontsize=9, fontname="helv")
                page.insert_text((20, 111), "logCP10K", fontsize=9, fontname="helv")
                doc.save(bad_pdf)
                doc.close()
                res_bad = lint_mod.lint_pdf(bad_pdf, min_font_pt=6.8, max_width_mm=174.0)
                if not any(b["rule"] == "no_nonstandard_plot_legend_or_axis_text" for b in res_bad["blocks"]):
                    return False, f"lint_pdf failed to block bad plot legend PDF: {res_bad['blocks']}"

                good_pdf = Path(td) / "good.pdf"
                doc = fitz.open()
                page = doc.new_page(width=320, height=220)
                page.insert_text((20, 40), "Average expression", fontsize=9, fontname="helv")
                page.insert_text((20, 70), "Proportion (%)", fontsize=9, fontname="helv")
                page.insert_text((20, 100), "CD4+ T cells", fontsize=9, fontname="helv")
                doc.save(good_pdf)
                doc.close()
                res_good = lint_mod.lint_pdf(good_pdf, min_font_pt=6.8, max_width_mm=174.0)
                if any(b["rule"] == "no_nonstandard_plot_legend_or_axis_text" for b in res_good["blocks"]):
                    return False, f"lint_pdf false-positived clean CNS PDF: {res_good['blocks']}"
                pdf_note = "source + real PDF verified"
            return True, f"per-panel plot legend/axis hard gate ({pdf_note})"

    if kind == "mentor_walkthrough_guard":
        with tempfile.TemporaryDirectory() as td:
            wb_dir = Path(td) / "wb"
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--init", str(wb_dir)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            img1 = wb_dir / "previews" / "fig1.png"
            img1.write_bytes(TINY_PNG_A)
            cfg_path = wb_dir / "workbench.json"
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg["nodes"][0]["steps"][0]["image"] = "previews/fig1.png"
            cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

            out_ok = Path(td) / "mentor_ok.html"
            p_ok = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(cfg_path), "--out", str(out_ok), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p_ok.returncode != 0:
                return False, f"mentor walkthrough starter failed: {p_ok.stderr[:240]}"
            h = out_ok.read_text(encoding="utf-8")
            for needle in ('class="rv-lead-why"', 'class="rv-guide-box"', 'class="rv-term-list"', "怎么看这张图", "本节带读"):
                if needle not in h:
                    return False, f"missing mentor walkthrough element {needle}"
            if not (h.index('class="rv-lead-why"') < h.index('<figure class="am-figure">') < h.index('class="rv-guide-box"') < h.index('class="rv-bio-box"')):
                return False, "wrong reading order: expected 分析目的 -> figure -> 怎么看这张图 -> 核心意义"

            # 缺 how_to_read 的带图卡片提醒 MISSING_HOW_TO_READ；陌生术语未解释提醒 UNEXPLAINED_TERM
            bad_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            bad_cfg["nodes"][0]["steps"][0].pop("how_to_read", None)
            bad_cfg["nodes"][0]["steps"][0].pop("reading", None)
            bad_cfg["nodes"][0]["steps"][0]["observation"] = "本图采用 Kitagawa–Oaxaca 加法分解得到 99.4% 结果。"
            bad_cfg["nodes"][0]["bio_thesis"] = "我们把这四张图织进主线，撬动整个微环境重塑。"
            p_bad_file = wb_dir / "bad_mentor.json"
            p_bad_file.write_text(json.dumps(bad_cfg, ensure_ascii=False), encoding="utf-8")
            p_bad = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--config", str(p_bad_file), "--out", str(Path(td) / "bad.html"), "--shell", "standalone"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            err = p_bad.stdout + "\n" + p_bad.stderr
            if "MISSING_HOW_TO_READ" not in err or "UNEXPLAINED_TERM" not in err or "AI_COPY_SMELL" not in err:
                return False, f"mentor checks missed warnings: {err[:280]}"
            return True, "mentor reading order, MISSING_HOW_TO_READ, UNEXPLAINED_TERM & AI_COPY_SMELL verified"

    if kind == "dual_column_overflow_guard":
        import re as _re

        exp_ver = case.get("expect_skill_version")
        if exp_ver:
            skill_txt = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
            if f'version: "{exp_ver}"' not in skill_txt:
                return False, f'SKILL.md missing version: "{exp_ver}"'

        with tempfile.TemporaryDirectory() as td:
            wb_dir = Path(td) / "wb"
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_workbench.py"), "--init", str(wb_dir)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            cfg_path = wb_dir / "workbench.json"
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            base_steps = cfg["nodes"][0]["steps"]
            ms_tpl = next((s for s in base_steps if s.get("card_role") == "manuscript"), base_steps[0])
            pr_tpl = next((s for s in base_steps if s.get("card_role") != "manuscript"), base_steps[-1])
            many_steps = []
            for i in range(1, 17):
                is_ms = i <= 4
                st = json.loads(json.dumps(ms_tpl if is_ms else pr_tpl))
                st["step_id"] = f"panel-P{i}"
                st["code"] = f"图{i}"
                st["step_no"] = f"步骤 1.{i}"
                st["title"] = f"多图卡防越界测试第 {i} 项"
                st["card_role"] = "manuscript" if is_ms else "process"
                st.pop("cross_links", None)
                if is_ms:
                    st["figure_id"] = f"Figure 1{chr(64 + i)}"
                else:
                    st.pop("figure_id", None)
                many_steps.append(st)
            cfg["nodes"][0]["steps"] = many_steps
            cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            out_html = Path(td) / "many16.html"
            p = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_workbench.py"),
                    "--config",
                    str(cfg_path),
                    "--out",
                    str(out_html),
                    "--shell",
                    "standalone",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if p.returncode != 0:
                return False, f"16-card build failed: {p.stderr[:260]}"
            h = out_html.read_text(encoding="utf-8")
            m_col = _re.search(r"\.review-column\{([^}]*)\}", h)
            if not m_col or "grid-template-columns:minmax(0,1fr)" not in m_col.group(1) or "overflow:hidden" not in m_col.group(1):
                return False, f"missing desktop .review-column grid-template-columns/overflow guard: {m_col.group(0) if m_col else None}"
            m_trk = _re.search(r"\.review-stepbar-track\{([^}]*)\}", h)
            if not m_trk or "overflow-x:auto" not in m_trk.group(1):
                return False, f"missing .review-stepbar-track overflow-x:auto: {m_trk.group(0) if m_trk else None}"
            nar_blocks = _re.findall(r"@media\(max-width:780px\)\{(.*?)\r?\n\}", h, _re.S)
            if not nar_blocks:
                return False, "missing @media(max-width:780px) block"
            nar_txt = "\n".join(nar_blocks)
            if ".review-column{display:block;overflow:visible}" not in nar_txt or ".review-stepbar-track{flex-wrap:wrap;overflow:visible}" not in nar_txt:
                return False, "missing narrow-screen overflow:visible resets for .review-column / .review-stepbar-track"
            for js_needle in (
                "review-stepbar-track",
                "rvStepbar.replaceChildren(prevBtn, track, nextBtn)",
                "track.scrollLeft += ev.deltaY",
                "const activeChip = track.querySelector('[aria-current=\"true\"]')",
                "track.scrollLeft +=",
            ):
                if js_needle not in h:
                    return False, f"missing JS stepbar-track snippet: {js_needle}"
            return True, "16-card dual-column grid clamp, stepbar-track scroll, narrow reset & active-chip sync verified"

    if kind == "dual_estimate_and_suite_consistency":
        exp_ver = case.get("expect_skill_version")
        if exp_ver:
            skill_txt = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
            if f'version: "{exp_ver}"' not in skill_txt:
                return False, f'SKILL.md missing version: "{exp_ver}"'

        base_forest = {
            "plot_code": "F_PEER",
            "upstream_logic_node": "node-4",
            "is_manuscript_fig": True,
            "is_quantitative": True,
            "visual_tier": "tier1_reference_panel",
            "reference_code": "R1-E",
            "chart_family": "forest",
            "palette_id": "forest_red_slate_v1",
            "ci_format": "paren_comma",
            "title_policy": "omit",
            "x_label": "Partial ρ",
            "legend_labels": ["Partial ρ (P < 0.05)", "Fixed-effect summary"],
            "series": [
                {
                    "label": "Cohort A",
                    "metric_name": "partial_rho",
                    "estimate_type": "partial_rho",
                    "biological_level": "sample_clinical",
                    "metric_family": "correlation",
                    "unit": "rho",
                    "aggregation_unit": "patient",
                    "channel": "x_axis",
                    "provenance": "standard_stat",
                }
            ],
        }
        r_ok_forest = validate_plot_spec(base_forest)
        if r_ok_forest["gate"] != "PASS":
            return False, f"clean single-estimate forest blocked: {r_ok_forest['blocks']}"

        dual_forest = json.loads(json.dumps(base_forest))
        dual_forest["plot_code"] = "F_DUAL"
        dual_forest["legend_labels"] = ["Raw ρ", "Partial ρ", "Fixed-effect summary"]
        r_dual = validate_plot_spec(dual_forest)
        if r_dual["gate"] != "BLOCK" or "no_defensive_raw_adjusted_dual_estimate" not in {b["rule"] for b in r_dual["blocks"]}:
            return False, f"dual raw+adjusted forest was not blocked: {r_dual}"

        dual_flag = json.loads(json.dumps(base_forest))
        dual_flag["dual_raw_adjusted_overlay"] = True
        r_flag = validate_plot_spec(dual_flag)
        if r_flag["gate"] != "BLOCK" or "no_defensive_raw_adjusted_dual_estimate" not in {b["rule"] for b in r_flag["blocks"]}:
            return False, f"dual_raw_adjusted_overlay=true was not blocked: {r_flag}"

        drift_forest = json.loads(json.dumps(base_forest))
        drift_forest["plot_code"] = "F_DRIFT"
        drift_forest["ci_format"] = "bracket_dash"
        drift_forest["palette_id"] = "other_palette"
        drift_forest["title_policy"] = "short_bold"
        drift_forest["suite_peers"] = [
            {
                "plot_code": "F_LOCKED",
                "chart_family": "forest",
                "palette_id": "forest_red_slate_v1",
                "ci_format": "paren_comma",
                "title_policy": "omit",
            },
            {
                "plot_code": "D_OTHER_FAMILY",
                "chart_family": "dotplot",
                "palette_id": "dotplot_seq_v1",
            },
        ]
        r_drift = validate_plot_spec(drift_forest)
        drift_msgs = [b["detail"] for b in r_drift["blocks"] if b["rule"] == "suite_chart_family_consistency"]
        if r_drift["gate"] != "BLOCK" or len(drift_msgs) != 3:
            return False, f"expected 3 suite drift blocks (palette/ci/title, ignoring dotplot peer), got {r_drift}"

        aligned_dist = {
            "plot_code": "D_NEW",
            "upstream_logic_node": "node-5",
            "is_manuscript_fig": True,
            "is_quantitative": True,
            "visual_tier": "tier2_integrated_pkg_viz",
            "package_name": "ggplot2",
            "plot_function": "geom_boxplot",
            "chart_family": "clinical_distribution",
            "palette_id": "resp_nr_v1",
            "distribution_geom": "boxplot_points",
            "title_policy": "omit",
            "suite_peers": [
                {
                    "plot_code": "D_LOCKED",
                    "chart_family": "clinical_distribution",
                    "palette_id": "resp_nr_v1",
                    "distribution_geom": "boxplot_points",
                    "title_policy": "omit",
                }
            ],
            "series": [
                {
                    "label": "Expression",
                    "metric_name": "expression",
                    "biological_level": "sample_clinical",
                    "metric_family": "expression",
                    "unit": "log2_norm",
                    "aggregation_unit": "patient",
                    "channel": "y_axis",
                    "provenance": "standard_stat",
                }
            ],
        }
        r_aligned = validate_plot_spec(aligned_dist)
        if r_aligned["gate"] != "PASS":
            return False, f"aligned suite peer unexpectedly blocked: {r_aligned['blocks']}"

        drift_geom = json.loads(json.dumps(aligned_dist))
        drift_geom["distribution_geom"] = "violin"
        r_geom = validate_plot_spec(drift_geom)
        if r_geom["gate"] != "BLOCK" or "suite_chart_family_consistency" not in {b["rule"] for b in r_geom["blocks"]}:
            return False, f"distribution_geom drift was not blocked: {r_geom}"

        return True, "single-primary forest allowed, dual raw+adjusted blocked, and suite_chart_family_consistency (4 fields) verified"

    if kind == "prototype_anchor_and_no_stitch_guard":
        exp_ver = case.get("expect_skill_version")
        if exp_ver:
            skill_txt = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
            if f'version: "{exp_ver}"' not in skill_txt:
                return False, f'SKILL.md missing version: "{exp_ver}"'

        aligned_sfl = {
            "plot_code": "F_NEW",
            "upstream_logic_node": "node-4",
            "is_manuscript_fig": True,
            "is_quantitative": True,
            "visual_tier": "tier2_sfl_catalog",
            "template_id": "bizard-0570",
            "chart_family": "forest",
            "palette_id": "forest_red_slate_v1",
            "ci_format": "paren_comma",
            "title_policy": "omit",
            "suite_peers": [
                {
                    "plot_code": "F_LOCKED",
                    "chart_family": "forest",
                    "visual_tier": "tier2_sfl_catalog",
                    "template_id": "bizard-0570",
                    "palette_id": "forest_red_slate_v1",
                    "ci_format": "paren_comma",
                    "title_policy": "omit",
                },
                {
                    "plot_code": "D_OTHER_FAMILY",
                    "chart_family": "dotplot",
                    "visual_tier": "tier2_sfl_catalog",
                    "template_id": "bizard-repo-0021",
                },
            ],
            "series": [
                {
                    "label": "Cohort A",
                    "metric_name": "partial_rho",
                    "biological_level": "sample_clinical",
                    "metric_family": "correlation",
                    "unit": "rho",
                    "aggregation_unit": "patient",
                    "channel": "x_axis",
                    "provenance": "standard_stat",
                }
            ],
        }
        r_ok = validate_plot_spec(aligned_sfl)
        if r_ok["gate"] != "PASS":
            return False, f"shared bizard-0570 peer unexpectedly blocked: {r_ok['blocks']}"

        mixed_tpl = json.loads(json.dumps(aligned_sfl))
        mixed_tpl["plot_code"] = "F_MIXED"
        mixed_tpl["template_id"] = "plotagent-for-interval-0003"
        r_mixed = validate_plot_spec(mixed_tpl)
        if r_mixed["gate"] != "BLOCK" or "suite_prototype_anchor_consistency" not in {b["rule"] for b in r_mixed["blocks"]}:
            return False, f"mixed SFL template_id was not blocked: {r_mixed}"

        canonical_mismatch = json.loads(json.dumps(aligned_sfl))
        canonical_mismatch["plot_code"] = "F_CANON_DRIFT"
        canonical_mismatch["canonical_anchor_id"] = "core_ref:PaperB_Fig3C"
        canonical_mismatch["suite_peers"] = [
            {
                "plot_code": "F_LOCKED",
                "chart_family": "forest",
                "canonical_anchor_id": "core_ref:PaperA_Fig2B",
            }
        ]
        r_canon = validate_plot_spec(canonical_mismatch)
        if r_canon["gate"] != "BLOCK" or "suite_prototype_anchor_consistency" not in {b["rule"] for b in r_canon["blocks"]}:
            return False, f"canonical_anchor_id mismatch was not blocked: {r_canon}"

        stitched_prov = json.loads(json.dumps(aligned_sfl))
        stitched_prov["plot_code"] = "F_STITCHED"
        stitched_prov["prototype_provenance"] = "stitched_drafts"
        r_stitch = validate_plot_spec(stitched_prov)
        if r_stitch["gate"] != "BLOCK" or "no_subjective_or_stitched_visual_style" not in {b["rule"] for b in r_stitch["blocks"]}:
            return False, f"stitched_drafts provenance was not blocked: {r_stitch}"

        stitched_flag = json.loads(json.dumps(aligned_sfl))
        stitched_flag["plot_code"] = "F_UNANCHORED"
        stitched_flag["unanchored_stitched_style"] = True
        r_flag = validate_plot_spec(stitched_flag)
        if r_flag["gate"] != "BLOCK" or "no_subjective_or_stitched_visual_style" not in {b["rule"] for b in r_flag["blocks"]}:
            return False, f"unanchored_stitched_style=true was not blocked: {r_flag}"

        return True, "shared bizard-0570 allowed, mixed template_id/canonical_anchor_id blocked, and stitched/subjective visual style blocked"

    if kind == "intra_panel_geom_and_top1_guard":
        exp_ver = case.get("expect_skill_version")
        if exp_ver:
            skill_txt = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
            if f'version: "{exp_ver}"' not in skill_txt:
                return False, f'SKILL.md missing version: "{exp_ver}"'

        base_spec = {
            "plot_code": "D_UNIFORM",
            "upstream_logic_node": "node-3",
            "is_manuscript_fig": True,
            "is_quantitative": True,
            "visual_tier": "tier2_integrated_pkg_viz",
            "package_name": "ggplot2",
            "plot_function": "geom_boxplot",
            "facet_geoms": ["boxplot", "boxplot", "boxplot"],
            "selection_rule": "single_quantitative_metric",
            "highlight_count": 1,
            "highlighted_ranks": [1],
            "series": [
                {
                    "label": "Score",
                    "metric_name": "risk_score",
                    "biological_level": "sample_clinical",
                    "metric_family": "expression",
                    "unit": "z_score",
                    "aggregation_unit": "patient",
                    "channel": "y_axis",
                    "geom": "boxplot",
                    "provenance": "standard_stat",
                }
            ],
        }
        r_ok = validate_plot_spec(base_spec)
        if r_ok["gate"] != "PASS":
            return False, f"uniform boxplot + top1 highlight unexpectedly blocked: {r_ok['blocks']}"

        mixed_facet = json.loads(json.dumps(base_spec))
        mixed_facet["plot_code"] = "D_MIXED_FACET"
        mixed_facet["facet_geoms"] = ["violin", "boxplot", "boxplot"]
        r_mf = validate_plot_spec(mixed_facet)
        if r_mf["gate"] != "BLOCK" or "intra_panel_geom_consistency" not in {b["rule"] for b in r_mf["blocks"]}:
            return False, f"mixed facet_geoms was not blocked: {r_mf}"

        mixed_series = json.loads(json.dumps(base_spec))
        mixed_series["plot_code"] = "D_MIXED_SERIES"
        mixed_series["facet_geoms"] = ["boxplot", "boxplot"]
        mixed_series["series"].append({
            "label": "Score B",
            "metric_name": "risk_score",
            "biological_level": "sample_clinical",
            "metric_family": "expression",
            "unit": "z_score",
            "aggregation_unit": "patient",
            "channel": "y_axis",
            "geom": "violin",
            "provenance": "standard_stat",
        })
        r_ms = validate_plot_spec(mixed_series)
        if r_ms["gate"] != "BLOCK" or "intra_panel_geom_consistency" not in {b["rule"] for b in r_ms["blocks"]}:
            return False, f"mixed series geom was not blocked: {r_ms}"

        bad_top1 = json.loads(json.dumps(base_spec))
        bad_top1["plot_code"] = "M_MULTI_HL"
        bad_top1["highlight_count"] = 2
        bad_top1["highlighted_ranks"] = [1, 4]
        r_hl = validate_plot_spec(bad_top1)
        if r_hl["gate"] != "BLOCK" or "single_metric_top1_highlight" not in {b["rule"] for b in r_hl["blocks"]}:
            return False, f"non-top1 highlight [1, 4] was not blocked: {r_hl}"

        return True, "uniform facet boxplot & #1 highlight allowed; mixed facet/series geom & [1, 4] highlight blocked"

    return False, f"unknown case kind: {kind}"


def main() -> int:
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]
    passed = 0
    failed = 0
    for c in cases:
        ok, detail = run_case(c)
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        else:
            failed += 1
        print(f"[{status}] {c['id']} {c['title']} -> {detail}")
    print(f"\nREGRESSION SUMMARY: {passed}/{len(cases)} PASS, {failed} FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
