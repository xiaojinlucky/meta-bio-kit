#!/usr/bin/env python3
"""Run the 16 historical-failure regression cases against cherry-pick (stdlib only)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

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
