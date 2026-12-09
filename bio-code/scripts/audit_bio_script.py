#!/usr/bin/env python3
"""bio-code 科研脚本风格与拆步规范静态审计工具（仅依赖 Python 标准库）。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SUPPORTED_SUFFIXES = {".r", ".py", ".rmd", ".qmd", ".sh", ".sbatch", ".slurm"}
CODE_SUFFIXES = {".r", ".py", ".rmd", ".qmd"}
SLURM_SUFFIXES = {".sh", ".sbatch", ".slurm"}

HEAVY_COMPUTE_RE = re.compile(
    r"\b(?:RunHarmony|IntegrateLayers|IntegrateData|FindAllMarkers|FindMarkers|"
    r"SCTransform|computeCommunProb|learn_graph|order_cells|slingshot|"
    r"sc\.tl\.umap|harmony_integrate|rank_genes_groups|infercnv|pyscenic|"
    r"DESeq|glmQLFit|glmFit|voom|blockwiseModules|ConstructNetwork|"
    r"run_rctd|run_cell2location|Cell2location|"
    r"GridSearchCV|RandomizedSearchCV|cross_val_score|optuna\.create_study|brm)\s*\("
)
RATE_LIMITING_STAGE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "integration_embedding",
        re.compile(r"\b(?:RunHarmony|IntegrateLayers|IntegrateData|SCTransform|harmony_integrate|sc\.tl\.umap)\s*\("),
    ),
    (
        "differential_expression",
        re.compile(r"\b(?:FindAllMarkers|FindMarkers|rank_genes_groups|DESeq|glmQLFit|glmFit|voom)\s*\("),
    ),
    (
        "cell_communication",
        re.compile(r"\b(?:computeCommunProb|runCellChat|nichenet|liana)\s*\("),
    ),
    (
        "trajectory_pseudotime",
        re.compile(r"\b(?:learn_graph|order_cells|slingshot|monocle3)\s*\("),
    ),
    (
        "grn_or_cnv",
        re.compile(r"\b(?:pyscenic|infercnv|run_pyscenic|run_grnboost2)\s*\("),
    ),
    (
        "deconv_or_coexpression",
        re.compile(r"\b(?:blockwiseModules|ConstructNetwork|run_rctd|run_cell2location|Cell2location)\s*\("),
    ),
    (
        "model_tuning_resampling",
        re.compile(r"\b(?:GridSearchCV|RandomizedSearchCV|cross_val_score|optuna\.create_study|brm)\s*\("),
    ),
)
PLOT_SAVE_RE = re.compile(
    r"\b(?:ggsave|cairo_pdf|CairoPDF|savefig)\s*\(|(?<![A-Za-z0-9_])pdf\s*\("
)
CHECKPOINT_SAVE_RE = re.compile(
    r"\b(?:saveRDS|qsave|qs_save|write_h5ad|write\.csv|write\.table|"
    r"write_tsv|write_csv|to_csv|to_parquet|save)\s*\("
)
WORKSPACE_WIPE_RE = re.compile(
    r"\brm\s*\(\s*list\s*=\s*ls\s*\([^)]*\)\s*(?:,[^)]*)?\)|^\s*%reset\b"
)
INLINE_INSTALL_RE = re.compile(
    r"\b(?:install\.packages|BiocManager::install|remotes::install_\w+|devtools::install_\w+)\s*\(|"
    r"^\s*!?pip(?:3)?\s+install\b"
)
PERSONAL_PATH_PATTERNS = (
    re.compile(r"(?<![A-Za-z]:)/Users/(?!Shared(?:/|$))[A-Za-z0-9._-]+/"),
    re.compile(r"(?<![A-Za-z0-9_.])/home/[A-Za-z0-9._-]+/"),
    re.compile(
        r"[A-Za-z]:[\\/]+Users[\\/]+"
        r"(?!(?:Public|Default(?: User)?|All Users)(?:[\\/]+|$))"
        r"[A-Za-z0-9._ -]+[\\/]+",
        re.IGNORECASE,
    ),
)
SHOWTEXT_RE = re.compile(
    r"(?i)\b(?:library|require)\s*\(\s*['\"]?showtext['\"]?\s*\)|\bshowtext::|\bshowtext_auto\s*\("
)
RAINBOW_JET_RE = re.compile(
    r"\brainbow\s*\(|\bcmap\s*=\s*['\"](?:jet|rainbow|hsv)['\"]|"
    r"\bscale_(?:color|fill)_gradientn\s*\([^)]*\brainbow\b"
)
CANVAS_FOOTNOTE_RE = re.compile(
    r"(?:caption\s*=|fig\.text\s*\()[^\n]*(?:threshold|filtered|quantile|clipped|"
    r"n_cells|score\s*[><=]|FDR|padj|ranked\s+by|filter_status|subset_rule)",
    re.IGNORECASE,
)
# 逐 panel 硬门禁：严禁在 plot legend / 坐标轴 / 分面标题中写入脚本拼接串、内部缩写、
# 误差棒/排序/作者年份/样本比例括号或 Fraction (%) 单位冲突（允许 CD4+ T cells、ln(CP10K + 1) 等合法写法）。
NONSTANDARD_PLOT_LABEL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "script_concat_legend_or_filter",
        re.compile(
            r"(?:"
            r"\b(?:KO|WT|KD|OE)\s*\+\s*(?:[A-Za-z0-9_]+\s+){0,2}(?:expr(?:ession)?|regulon|DEGs?|TFs?|score|filter|only)\b"
            r"|\bexpr(?:ession)?\s*\+\s*(?:regulon|KO|WT|DEGs?|TFs?)\b"
            r"|\+\s*regulon\b"
            r")",
            re.IGNORECASE,
        ),
    ),
    (
        "internal_stage_or_pipeline_shorthand",
        re.compile(
            r"(?:"
            r"\b(?:[A-Z]\d+|Stage\s*\d+)\s+[A-Za-z]+\s+source\b"
            r"|\b(?:raw_v\d+|post[\s_-]?basic|in-sample|preselector|QC_[A-Za-z0-9]+|Step0?\d+[a-z]?|tmp_[A-Za-z0-9]+|is_kept|flag_pass)\b"
            r"|\bMean\s+logCP10K\b"
            r"|\bDetected\s*\(%\)"
            r"|\b(?:Pct|Avg)\.?\s+expr(?:essed|ession)?\b"
            r")",
            re.IGNORECASE,
        ),
    ),
    (
        "fraction_percent_unit_conflict",
        re.compile(r"\bFraction\b[^()\n]{0,40}\(%\)", re.IGNORECASE),
    ),
    (
        "errorbar_or_ci_on_axis_or_legend",
        re.compile(
            r"(?:"
            r"\(\s*(?:mean\s*(?:\+/-|±)\s*(?:SE|SEM|SD|s\.e\.m\.|s\.d\.)|median\s*(?:\+/-|±)\s*IQR|95%\s*CI)\s*\)"
            r"|\+/-"
            r")",
            re.IGNORECASE,
        ),
    ),
    (
        "sorting_instruction_on_canvas",
        re.compile(r"\b(?:ordered|ranked|sorted)\s+by\b", re.IGNORECASE),
    ),
    (
        "author_year_on_canvas",
        re.compile(r"\bin\s+[A-Z][a-z]{2,}\s+(?:19|20)\d{2}\b"),
    ),
    (
        "sample_ratio_parentheses",
        re.compile(
            r"\(\s*(?:\d+\s*/\s*\d+(?:\s+(?:mice|samples|patients|cohorts|replicates))?|#[0-9]+/\d+)\s*\)",
            re.IGNORECASE,
        ),
    ),
    (
        "ascii_log2fc_or_spoiler_bracket",
        re.compile(
            r"(?:"
            r"\blog2FC\b"
            r"|\((?:[A-Z]\d+|Stage\s*\d+)\s+peak\)"
            r"|\bn\.s\."
            r")",
            re.IGNORECASE,
        ),
    ),
)
VISIBLE_LABEL_CALL_RE = re.compile(
    r"\b(?:labs|xlab|ylab|ggtitle|annotate|guide_legend|guide_colorbar|guide_colourbar|"
    r"scale_(?:color|colour|fill|size|shape|linetype|alpha|x|y)_[A-Za-z0-9_]+|"
    r"Legend|Heatmap|set_xlabel|set_ylabel|set_title|suptitle|xlabel|ylabel|title|legend|colorbar|set_label)\s*\(",
    re.IGNORECASE,
)
VISIBLE_LABEL_KW_PREFIX_RE = re.compile(
    r"(?:\b(?:title|label|labels|xlab|ylab|x|y|name|color|colour|fill|size|shape|linetype)\s*=\s*(?:c\s*\([^)]*)?)$",
    re.IGNORECASE,
)
INPLACE_CHECK_RE = re.compile(
    r"\b(?:dim|head|tail|table|length|nrow|ncol|summary|str|print|cat|message|"
    r"value_counts|info|describe)\s*\(|\.(?:shape|columns|dtypes)\b|"
    r"\.(?:head|value_counts|info)\s*\("
)
COMPUTE_SIGNAL_RE = re.compile(
    r"\b(?:readRDS|read\.delim|read\.csv|read_excel|read_h5ad|read_csv|"
    r"RunHarmony|IntegrateLayers|FindAllMarkers|FindMarkers|SCTransform|"
    r"sc\.tl\.|rank_genes_groups|merge|left_join|inner_join)\s*\("
)
PYTHON_CLI_MARKER_RE = re.compile(r"\b(?:argparse|click|typer|unittest|pytest|dataclass)\b")
CHUNK_HEADER_RE = re.compile(r"^\s*```\{\s*(r|python)\b[^}]*\}\s*$", re.IGNORECASE)
CHUNK_END_RE = re.compile(r"^\s*```\s*$")
SINGLE_SCRIPT_CALL_RE = re.compile(
    r"\b(?:Rscript|python|python3)\b[^\n]*?\b0*\d+[_-][A-Za-z0-9_.-]+\.(?:R|r|py)\b"
)


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    severity: str
    rule: str
    message: str


def _scan_unit_literals(
    numbered_lines: list[tuple[int, str]],
) -> tuple[str, list[dict[str, object]]]:
    """扫描代码块中的所有字符串字面量，并保留原始文件行号；剥离注释避免误报。"""
    unit_text = "\n".join(raw for _, raw in numbered_lines)
    line_map = [ln_no for ln_no, _ in numbered_lines]
    masked: list[str] = []
    literals: list[dict[str, object]] = []
    i = 0
    n = len(unit_text)
    line_idx = 0
    while i < n:
        ch = unit_text[i]
        if ch == "\n":
            masked.append("\n")
            line_idx += 1
            i += 1
            continue
        if ch == "#":
            while i < n and unit_text[i] != "\n":
                masked.append(" ")
                i += 1
            continue
        if ch in {"'", '"'}:
            quote = ch
            start = i
            start_line = line_map[line_idx] if line_idx < len(line_map) else 1
            i += 1
            buf: list[str] = []
            while i < n:
                c = unit_text[i]
                if c == "\\" and i + 1 < n:
                    nxt = unit_text[i + 1]
                    buf.append("\n" if nxt == "n" else nxt)
                    if nxt == "\n":
                        line_idx += 1
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                if c == "\n":
                    line_idx += 1
                buf.append(c)
                i += 1
            seg = unit_text[start:i]
            masked.append("".join("\n" if c == "\n" else " " for c in seg))
            literals.append({"start": start, "end": i, "line": start_line, "value": "".join(buf)})
            continue
        masked.append(ch)
        i += 1
    return "".join(masked), literals


def _find_call_ranges(masked: str, call_re: re.Pattern[str]) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    n = len(masked)
    for m in call_re.finditer(masked):
        depth = 1
        i = m.end()
        while i < n and depth > 0:
            if masked[i] == "(":
                depth += 1
            elif masked[i] == ")":
                depth -= 1
            i += 1
        ranges.append((m.start(), i))
    return ranges


def _check_nonstandard_plot_labels(
    file_label: str,
    numbered_lines: list[tuple[int, str]],
) -> list[Finding]:
    """逐 panel 硬拦截可见绘图标签与 plot legend 中的非 CNS 规范文案。"""
    masked, literals = _scan_unit_literals(numbered_lines)
    if not literals:
        return []
    seen_offsets: set[int] = set()
    candidates: list[dict[str, object]] = []
    for start, end in _find_call_ranges(masked, VISIBLE_LABEL_CALL_RE):
        for lit in literals:
            lit_start = int(lit["start"])  # type: ignore[arg-type]
            if start <= lit_start < end and lit_start not in seen_offsets:
                seen_offsets.add(lit_start)
                candidates.append(lit)
    for lit in literals:
        lit_start = int(lit["start"])  # type: ignore[arg-type]
        if lit_start in seen_offsets:
            continue
        prefix = masked[max(0, lit_start - 90):lit_start]
        if VISIBLE_LABEL_KW_PREFIX_RE.search(prefix):
            seen_offsets.add(lit_start)
            candidates.append(lit)

    out: list[Finding] = []
    seen_hits: set[tuple[int, str, str]] = set()
    for lit in candidates:
        val = " ".join(str(lit["value"]).split())
        if not val:
            continue
        ln_no = int(lit["line"])  # type: ignore[arg-type]
        for cat, rx in NONSTANDARD_PLOT_LABEL_PATTERNS:
            m = rx.search(val)
            if m:
                key = (ln_no, cat, m.group(0).lower())
                if key not in seen_hits:
                    seen_hits.add(key)
                    out.append(
                        Finding(
                            file_label,
                            ln_no,
                            "FAIL",
                            "plot_nonstandard_legend_or_axis_text",
                            f"图内 plot legend / 坐标轴 / 标题出现非 CNS 规范文案（{cat}: '{m.group(0)}'），请改为简短规范学术英语并将统计/筛选定义移入图外 figure legend",
                        )
                    )
    return out


def _strip_quotes_and_comment(line: str) -> str:
    """去掉字符串字面量与行尾注释，仅用于语法模式辅助判断。"""
    out: list[str] = []
    quote: str | None = None
    escaped = False
    for ch in line:
        if quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in {"'", '"'}:
            quote = ch
            out.append(" ")
            continue
        if ch == "#":
            break
        out.append(ch)
    return "".join(out)


def _extract_code_units(path: Path, text: str) -> list[tuple[str, list[tuple[int, str]]]]:
    """把普通脚本或 Rmd/qmd 代码块统一抽取为 (语言, [(真实行号, 源码行), ...])。"""
    suffix = path.suffix.lower()
    lines = text.splitlines()
    if suffix == ".py":
        return [("python", [(idx, ln) for idx, ln in enumerate(lines, start=1)])]
    if suffix == ".r":
        return [("r", [(idx, ln) for idx, ln in enumerate(lines, start=1)])]
    if suffix in {".rmd", ".qmd"}:
        units: list[tuple[str, list[tuple[int, str]]]] = []
        current_lang: str | None = None
        buf: list[tuple[int, str]] = []
        for idx, ln in enumerate(lines, start=1):
            if current_lang is None:
                m = CHUNK_HEADER_RE.match(ln)
                if m:
                    current_lang = m.group(1).lower()
                    buf = []
                continue
            if CHUNK_END_RE.match(ln):
                units.append((current_lang, buf))
                current_lang = None
                buf = []
                continue
            buf.append((idx, ln))
        if current_lang is not None and buf:
            units.append((current_lang, buf))
        return units
    return []


def _audit_code_unit(
    file_label: str,
    lang: str,
    numbered_lines: list[tuple[int, str]],
    check_file_structure: bool,
) -> list[Finding]:
    findings: list[Finding] = []
    active_lines: list[tuple[int, str]] = []
    for ln_no, raw in numbered_lines:
        stripped = raw.strip()
        if stripped and not stripped.startswith("#"):
            active_lines.append((ln_no, raw))

    compute_lines: list[int] = []
    stage_first_line: dict[str, int] = {}
    plot_save_lines: list[int] = []
    checkpoint_lines: list[int] = []
    pdf_savefig_lines: list[int] = []
    has_fonttype_42 = False
    has_inplace_check = False
    has_compute_signal = False
    has_cli_marker = False

    for ln_no, raw in numbered_lines:
        for pattern in PERSONAL_PATH_PATTERNS:
            if pattern.search(raw):
                findings.append(
                    Finding(
                        file_label,
                        ln_no,
                        "FAIL",
                        "personal_absolute_path",
                        "包含个人主目录绝对路径，请改为相对项目路径、环境变量或配置参数",
                    )
                )
                break

        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        code_only = _strip_quotes_and_comment(raw)

        if WORKSPACE_WIPE_RE.search(code_only):
            findings.append(
                Finding(
                    file_label,
                    ln_no,
                    "FAIL",
                    "workspace_wipe",
                    "禁止在脚本内清空全局工作区（rm(list = ls()) / %reset）",
                )
            )
        if INLINE_INSTALL_RE.search(stripped):
            findings.append(
                Finding(
                    file_label,
                    ln_no,
                    "FAIL",
                    "inline_package_install",
                    "禁止在分析脚本内写入装包命令，请将环境准备与分析代码分离",
                )
            )
        if lang == "r" and SHOWTEXT_RE.search(code_only):
            findings.append(
                Finding(
                    file_label,
                    ln_no,
                    "FAIL",
                    "plot_showtext_forbidden",
                    "禁止使用 showtext（会把 PDF 矢量文字转为不可编辑轮廓），请改用 cairo_pdf 与系统 Arial",
                )
            )
        if RAINBOW_JET_RE.search(stripped):
            findings.append(
                Finding(
                    file_label,
                    ln_no,
                    "WARN",
                    "plot_rainbow_or_jet",
                    "避免使用 rainbow/jet/hsv 色阶，请改为色盲友好离散色或有序连续色阶",
                )
            )
        if CANVAS_FOOTNOTE_RE.search(stripped):
            findings.append(
                Finding(
                    file_label,
                    ln_no,
                    "WARN",
                    "plot_canvas_method_footnote",
                    "不要在图面底部或边角绘制阈值、筛选或方法说明注脚，请移至图外图注",
                )
            )

        if ";" in code_only and not re.search(r"\bfor\s*\(", code_only):
            parts = [p.strip() for p in code_only.split(";") if p.strip()]
            if len(parts) >= 2:
                findings.append(
                    Finding(
                        file_label,
                        ln_no,
                        "WARN",
                        "semicolon_chained_actions",
                        "避免用分号把多个独立操作挤在同一行，保持一行一个清晰动作",
                    )
                )

        if lang == "python" and re.match(r"^\s*class\s+[A-Za-z_]\w*", code_only):
            findings.append(
                Finding(
                    file_label,
                    ln_no,
                    "WARN",
                    "excessive_oop_wrapper",
                    "科研分析脚本优先线性命令式平铺，避免无必要地把分析步骤封装成 class",
                )
            )

        if HEAVY_COMPUTE_RE.search(code_only):
            compute_lines.append(ln_no)
        for stage_name, stage_re in RATE_LIMITING_STAGE_PATTERNS:
            if stage_name not in stage_first_line and stage_re.search(code_only):
                stage_first_line[stage_name] = ln_no
        if PLOT_SAVE_RE.search(code_only):
            plot_save_lines.append(ln_no)
        if CHECKPOINT_SAVE_RE.search(code_only):
            checkpoint_lines.append(ln_no)
        if lang == "python" and re.search(r"savefig\s*\([^)]*\.pdf\b", stripped, re.IGNORECASE):
            pdf_savefig_lines.append(ln_no)
        if lang == "python" and re.search(r"pdf\.fonttype['\"]?\s*[:=]\s*42\b", stripped):
            has_fonttype_42 = True
        if INPLACE_CHECK_RE.search(code_only):
            has_inplace_check = True
        if COMPUTE_SIGNAL_RE.search(code_only):
            has_compute_signal = True
        if PYTHON_CLI_MARKER_RE.search(code_only):
            has_cli_marker = True

    findings.extend(_check_nonstandard_plot_labels(file_label, numbered_lines))

    if has_cli_marker or len(active_lines) >= 300:
        findings = [f for f in findings if f.rule != "excessive_oop_wrapper"]

    if len(stage_first_line) >= 2:
        stages_list = ", ".join(stage_first_line.keys())
        first_stage_line = min(stage_first_line.values())
        findings.append(
            Finding(
                file_label,
                first_stage_line,
                "WARN",
                "multi_rate_limiting_stages_serialized",
                f"单份脚本串行了多个耗时限速阶段（{stages_list}），建议按限速任务拆分为独立编号脚本并逐段落盘全量检查点，避免局部调整导致整条链路重跑",
            )
        )

    if compute_lines and plot_save_lines:
        if not checkpoint_lines:
            findings.append(
                Finding(
                    file_label,
                    plot_save_lines[0],
                    "FAIL",
                    "monolith_compute_and_plot_no_checkpoint",
                    "耗时限速计算与绘图保存混在同一脚本且未落盘检查点，请拆分为前置计算与下游可视化脚本",
                )
            )
        else:
            findings.append(
                Finding(
                    file_label,
                    plot_save_lines[0],
                    "WARN",
                    "monolith_compute_and_plot_mixed",
                    "虽已保存检查点，仍建议把「准备绘图数据 + 出图保存」拆到独立脚本以便快速调图",
                )
            )

    if pdf_savefig_lines and not has_fonttype_42:
        findings.append(
            Finding(
                file_label,
                pdf_savefig_lines[0],
                "WARN",
                "matplotlib_missing_fonttype_42",
                "导出矢量 PDF 前请设置 plt.rcParams['pdf.fonttype'] = 42 以保留可编辑文字层",
            )
        )

    if check_file_structure and len(active_lines) >= 15:
        header_window = numbered_lines[:8]
        has_header = False
        for _, raw in header_window:
            s = raw.strip()
            if s.startswith("#!") or "coding:" in s or "coding=" in s:
                continue
            if s.startswith("#") and len(re.sub(r"[#=\-*\s]", "", s)) >= 6:
                has_header = True
                break
        if not has_header:
            findings.append(
                Finding(
                    file_label,
                    1,
                    "WARN",
                    "missing_script_header",
                    "脚本开头缺少简短说明注释（交代用途、运行环境、输入与输出文件）",
                )
            )

    if check_file_structure and len(active_lines) >= 20 and has_compute_signal and not has_inplace_check:
        findings.append(
            Finding(
                file_label,
                active_lines[0][0],
                "WARN",
                "missing_inplace_check",
                "未检测到维度、前几行或分组计数的就地核对，建议在关键步骤加入 dim/head/table 或 shape 检查",
            )
        )

    return findings


def audit_target(target: Path) -> list[Finding]:
    findings: list[Finding] = []
    files: list[Path]
    base_dir: Path
    if target.is_file():
        files = [target]
        base_dir = target.parent
    else:
        files = sorted(
            p for p in target.rglob("*")
            if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES and "__pycache__" not in p.parts
        )
        base_dir = target

    single_step_slurm_files: list[Path] = []
    for path in files:
        try:
            label = path.relative_to(base_dir).as_posix()
        except ValueError:
            label = path.name
        text = path.read_text(encoding="utf-8", errors="replace")
        suffix = path.suffix.lower()

        if suffix in CODE_SUFFIXES:
            units = _extract_code_units(path, text)
            if suffix in {".r", ".py"} and units:
                findings.extend(_audit_code_unit(label, units[0][0], units[0][1], check_file_structure=True))
            else:
                for lang, chunk_lines in units:
                    findings.extend(_audit_code_unit(label, lang, chunk_lines, check_file_structure=False))
        elif suffix in SLURM_SUFFIXES:
            for ln_no, raw in enumerate(text.splitlines(), start=1):
                for pattern in PERSONAL_PATH_PATTERNS:
                    if pattern.search(raw):
                        findings.append(
                            Finding(
                                label,
                                ln_no,
                                "FAIL",
                                "personal_absolute_path",
                                "作业脚本包含个人主目录绝对路径，请改用相对路径或环境变量",
                            )
                        )
                        break
            if "#SBATCH" in text:
                calls = SINGLE_SCRIPT_CALL_RE.findall(text)
                if len(calls) == 1:
                    single_step_slurm_files.append(path)

    if target.is_dir() and len(single_step_slurm_files) >= 3:
        first = single_step_slurm_files[0]
        try:
            label = first.relative_to(base_dir).as_posix()
        except ValueError:
            label = first.name
        findings.append(
            Finding(
                label,
                1,
                "WARN",
                "fragmented_slurm_jobs",
                f"检测到 {len(single_step_slurm_files)} 个各跑单步脚本的独立 Slurm 作业，建议把有顺序依赖的步骤合并写入同一个 Slurm 脚本依次执行",
            )
        )

    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查科研/生信脚本是否符合线性分步与出图规范")
    parser.add_argument("target", help="待检查的脚本文件或目录路径")
    parser.add_argument("--strict", action="store_true", help="存在 WARN 时也返回非零退出码")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出全部检查结果")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"错误：路径不存在：{target}", file=sys.stderr)
        return 2

    findings = audit_target(target)
    fail_count = sum(1 for f in findings if f.severity == "FAIL")
    warn_count = sum(1 for f in findings if f.severity == "WARN")

    if args.json:
        payload = {
            "target": str(target),
            "fail": fail_count,
            "warn": warn_count,
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for f in findings:
            print(f"[{f.severity}] {f.file}:{f.line} {f.rule} - {f.message}")
        print(f"SUMMARY: {fail_count} FAIL, {warn_count} WARN")

    if fail_count > 0:
        return 2
    if args.strict and warn_count > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
