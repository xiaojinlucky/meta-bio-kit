#!/usr/bin/env python3
"""轻量科研图件 PDF 与源码质检器（无重型图库依赖）。

检查项目：
  - 源码规则（可选 --code）：拦截 R showtext（摧毁 PDF 文字层），逐 panel 硬拦截 plot legend / 坐标轴 / 分面的非 CNS 规范文案（code_no_nonstandard_plot_legend_or_axis_text），提示 jet/rainbow 与全局机械加粗。
  - PDF 矢量层（安装 pymupdf 时自动启用）：
      * 画布物理尺寸（20–174 mm）与自然长宽比（0.35–3.0）；
      * 无效白边占比（no_excessive_whitespace：单边白边 > 10% 或外接框外空白面积 > 22% 即 BLOCK）；
      * 可选 `--trim` 无损重设 PDF MediaBox/CropBox 消除四周多余白边（默认保留 4 pt 均匀呼吸边，保留矢量文字层），配合 `--sync-png` 同步渲染 300 dpi 紧边 PNG；
      * 文字层是否保留（非空）；
      * 最小字号（默认 >= 6.8 pt）；
      * 严禁画布底部或边角出现方法/阈值/筛选漏斗注脚文字（no_canvas_method_footnote）；
      * 逐 panel 硬拦截 plot legend / 坐标轴 / 分面中的脚本拼接串、内部缩写、误差棒/排序/作者年份/样本比例括号与单位冲突（no_nonstandard_plot_legend_or_axis_text）；
      * 提示非无衬线字体、英文图面混入中文、过长单行文本。

退出码：0 表示 ALLOW 或 DEGRADED（无 BLOCK 项）；2 表示 BLOCK（存在必须修复的硬缺陷）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PT_PER_MM = 72.0 / 25.4
CJK_RX = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
SANS_WHITELIST = (
    "arial", "helvetica", "liberationsans", "nimbussans", "dejavusans",
    "freesans", "calibri", "roboto", "opensans", "lato", "sourcesans",
)

CODE_BLOCKS = [
    (re.compile(r"\b(?:library|require)\s*\(\s*['\"]?showtext['\"]?\s*\)"), "code_no_showtext", "加载 showtext 会把文字转轮廓，导致矢量文字层丢失"),
    (re.compile(r"\bshowtext_auto\s*\("), "code_no_showtext", "调用 showtext_auto() 会摧毁 PDF 文字层"),
]

CODE_WARNS = [
    (re.compile(r"""(?:cmap|colormap)\s*=\s*['"](?:jet|rainbow)['"]|\brainbow\s*\(""", re.I), "code_no_jet_rainbow", "定量色带使用了 jet/rainbow"),
    (re.compile(r"""(?:axes\.labelweight|axes\.titleweight|font\.weight)['"]?\s*\]?\s*[=:]\s*['"]bold['"]"""), "code_no_mechanical_bold", "全局文字默认加粗"),
]

FOOTNOTE_PATTERNS = [
    re.compile(r"\bTarget\s+pool\s*:", re.I),
    re.compile(r"\bNot\s+in\s+prior\s*:", re.I),
    re.compile(r"\bclipped\s+to\s+\d", re.I),
    re.compile(r"\branked\s+by\b", re.I),
    re.compile(r"\bBottom\s+n\s+values\b", re.I),
    re.compile(r"\b(?:score|RNA|mean|expr|pct)\s*(?:>=|<=|>|<)\s*0?\.\d+", re.I),
    re.compile(r"\b\d+\s+(?:up|genes|cells)\s*->\s*\d+", re.I),
    re.compile(r"\*\s*Contact-dependent", re.I),
    re.compile(r"\b(?:in-sample|preselector|post[\s_-]?basic|QC[\s_-]?epithelial)\b", re.I),
]

CUSTOM_METRIC_WARN_PATTERNS = [
    re.compile(r"\b(?:Composite\s+(?:Score|Index)|Custom\s+(?:Score|Index)|Combined\s+Funnel\s+Score)\b", re.I),
]

# 逐 panel 硬门禁：严禁 plot legend / 坐标轴 / 分面出现脚本拼接串、内部缩写、
# 误差棒/排序/作者年份/样本比例括号或单位冲突（允许 CD4+ T cells、H&E + zones、ln(CP10K + 1)、log2 fold change）。
NONSTANDARD_CANVAS_TEXT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "script_concat_legend_or_filter",
        re.compile(
            r"(?:"
            r"\b(?:KO|WT|KD|OE)\s*\+\s*(?:[A-Za-z0-9_]+\s+){0,2}(?:expr(?:ession)?|regulon|DEGs?|TFs?|score|filter|only)\b"
            r"|\bexpr(?:ession)?\s*\+\s*(?:regulon|KO|WT|DEGs?|TFs?)\b"
            r"|\+\s*regulon\b"
            r")",
            re.I,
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
            re.I,
        ),
    ),
    (
        "fraction_percent_unit_conflict",
        re.compile(r"\bFraction\b[^()\n]{0,40}\(%\)", re.I),
    ),
    (
        "errorbar_or_ci_on_axis_or_legend",
        re.compile(
            r"(?:"
            r"\(\s*(?:mean\s*(?:\+/-|±)\s*(?:SE|SEM|SD|s\.e\.m\.|s\.d\.)|median\s*(?:\+/-|±)\s*IQR|95%\s*CI)\s*\)"
            r"|\+/-"
            r")",
            re.I,
        ),
    ),
    (
        "sorting_instruction_on_canvas",
        re.compile(r"\b(?:ordered|ranked|sorted)\s+by\b", re.I),
    ),
    (
        "author_year_on_canvas",
        re.compile(r"\bin\s+[A-Z][a-z]{2,}\s+(?:19|20)\d{2}\b"),
    ),
    (
        "sample_ratio_parentheses",
        re.compile(
            r"\(\s*(?:\d+\s*/\s*\d+(?:\s+(?:mice|samples|patients|cohorts|replicates))?|#[0-9]+/\d+)\s*\)",
            re.I,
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
            re.I,
        ),
    ),
)

VISIBLE_LABEL_CALL_RE = re.compile(
    r"\b(?:labs|xlab|ylab|ggtitle|annotate|guide_legend|guide_colorbar|guide_colourbar|"
    r"scale_(?:color|colour|fill|size|shape|linetype|alpha|x|y)_[A-Za-z0-9_]+|"
    r"Legend|Heatmap|set_xlabel|set_ylabel|set_title|suptitle|xlabel|ylabel|title|legend|colorbar|set_label)\s*\(",
    re.I,
)
VISIBLE_LABEL_KW_PREFIX_RE = re.compile(
    r"(?:\b(?:title|label|labels|xlab|ylab|x|y|name|color|colour|fill|size|shape|linetype)\s*=\s*(?:c\s*\([^)]*)?)$",
    re.I,
)


def _match_all_nonstandard_canvas_text(text: str) -> list[tuple[str, str]]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    hits: list[tuple[str, str]] = []
    for category, pattern in NONSTANDARD_CANVAS_TEXT_PATTERNS:
        m = pattern.search(cleaned)
        if m:
            hits.append((category, m.group(0)))
    return hits


def _scan_source_literals(text: str) -> tuple[str, list[dict[str, Any]]]:
    """剥离注释并将字符串字面量替换为等长占位符，同时记录每个字面量的源码位置与内容。"""
    masked: list[str] = []
    literals: list[dict[str, Any]] = []
    i = 0
    n = len(text)
    line_no = 1
    while i < n:
        ch = text[i]
        if ch == "\n":
            masked.append("\n")
            line_no += 1
            i += 1
            continue
        if ch == "#":
            while i < n and text[i] != "\n":
                masked.append(" ")
                i += 1
            continue
        if ch in {"'", '"'}:
            quote = ch
            start = i
            start_line = line_no
            i += 1
            buf: list[str] = []
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    nxt = text[i + 1]
                    buf.append("\n" if nxt == "n" else nxt)
                    if nxt == "\n":
                        line_no += 1
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                if c == "\n":
                    line_no += 1
                buf.append(c)
                i += 1
            seg = text[start:i]
            masked.append("".join("\n" if c == "\n" else " " for c in seg))
            literals.append({"start": start, "end": i, "line": start_line, "value": "".join(buf)})
            continue
        masked.append(ch)
        i += 1
    return "".join(masked), literals


def _call_ranges(masked_code: str, call_re: re.Pattern[str]) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    n = len(masked_code)
    for m in call_re.finditer(masked_code):
        depth = 1
        i = m.end()
        while i < n and depth > 0:
            if masked_code[i] == "(":
                depth += 1
            elif masked_code[i] == ")":
                depth -= 1
            i += 1
        ranges.append((m.start(), i))
    return ranges


def lint_source(code_path: Path) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    blocks, warns = [], []
    txt = code_path.read_text(encoding="utf-8", errors="ignore")
    for rx, rule, msg in CODE_BLOCKS:
        if rx.search(txt):
            blocks.append({"rule": rule, "detail": msg})
    for rx, rule, msg in CODE_WARNS:
        if rx.search(txt):
            warns.append({"rule": rule, "detail": msg})

    masked, literals = _scan_source_literals(txt)
    cand_offsets: set[int] = set()
    candidates: list[dict[str, Any]] = []
    for start, end in _call_ranges(masked, VISIBLE_LABEL_CALL_RE):
        for lit in literals:
            if start <= lit["start"] < end and lit["start"] not in cand_offsets:
                cand_offsets.add(lit["start"])
                candidates.append(lit)
    for lit in literals:
        if lit["start"] in cand_offsets:
            continue
        prefix = masked[max(0, lit["start"] - 90):lit["start"]]
        if VISIBLE_LABEL_KW_PREFIX_RE.search(prefix):
            cand_offsets.add(lit["start"])
            candidates.append(lit)

    bad_hits: list[str] = []
    seen_hits: set[tuple[int, str, str]] = set()
    for lit in candidates:
        for cat, matched in _match_all_nonstandard_canvas_text(lit["value"]):
            key = (lit["line"], cat, matched.lower())
            if key not in seen_hits:
                seen_hits.add(key)
                bad_hits.append(f"L{lit['line']}[{cat}]: {lit['value'][:60]}")
    if bad_hits:
        blocks.append({
            "rule": "code_no_nonstandard_plot_legend_or_axis_text",
            "detail": f"绘图源码的 plot legend / 坐标轴 / 标题出现非 CNS 规范文案: {' ; '.join(bad_hits[:4])}",
        })
    return blocks, warns


def _measure_page_whitespace(page: Any, fitz_mod: Any, dpi: int = 150) -> dict[str, Any]:
    """测量 PDF 页面真实非白墨迹外接框与四周无效白边占比。"""
    scale = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz_mod.Matrix(scale, scale), colorspace=fitz_mod.csGRAY, alpha=False)
    w, h = pix.width, pix.height
    bbox_px = None
    try:
        from PIL import Image  # type: ignore

        im = Image.frombytes("L", (w, h), pix.samples)
        bbox_px = im.point(lambda v: 255 if v < 245 else 0).getbbox()
    except ImportError:
        samples = pix.samples
        top = bottom = left = right = None
        for y in range(h):
            row = samples[y * w : (y + 1) * w]
            if min(row) < 245:
                if top is None:
                    top = y
                bottom = y + 1
                for x, val in enumerate(row):
                    if val < 245:
                        if left is None or x < left:
                            left = x
                        break
                for x in range(w - 1, -1, -1):
                    if row[x] < 245:
                        if right is None or x + 1 > right:
                            right = x + 1
                        break
        if top is not None and bottom is not None and left is not None and right is not None:
            bbox_px = (left, top, right, bottom)

    if not bbox_px:
        return {
            "empty": True,
            "margins_pct": {"left": 100.0, "right": 100.0, "top": 100.0, "bottom": 100.0},
            "blank_area_pct": 100.0,
            "ink_rect_pt": None,
        }

    x0_px, y0_px, x1_px, y1_px = bbox_px
    m_left = x0_px / w
    m_right = (w - x1_px) / w
    m_top = y0_px / h
    m_bottom = (h - y1_px) / h
    content_area = ((x1_px - x0_px) / w) * ((y1_px - y0_px) / h)
    blank_area = max(0.0, 1.0 - content_area)
    rect = page.rect
    ink_rect_pt = fitz_mod.Rect(
        rect.x0 + x0_px / scale,
        rect.y0 + y0_px / scale,
        rect.x0 + x1_px / scale,
        rect.y0 + y1_px / scale,
    )
    return {
        "empty": False,
        "margins_pct": {
            "left": round(m_left * 100.0, 1),
            "right": round(m_right * 100.0, 1),
            "top": round(m_top * 100.0, 1),
            "bottom": round(m_bottom * 100.0, 1),
        },
        "blank_area_pct": round(blank_area * 100.0, 1),
        "ink_rect_pt": ink_rect_pt,
    }


def trim_pdf_whitespace(
    pdf_path: Path,
    pad_pt: float = 4.0,
    sync_png: bool = False,
    png_dpi: int = 300,
    out_pdf: Path | None = None,
) -> dict[str, Any]:
    """优先调用开源成熟工具 pdfCropMargins 消除 PDF 四周多余白边（未安装时回退 PyMuPDF），保留矢量文字层并可选同步 300 dpi PNG。"""
    try:
        import pymupdf as fitz  # type: ignore
    except ImportError:
        import fitz  # type: ignore

    doc = fitz.open(str(pdf_path))
    if len(doc) == 0:
        doc.close()
        raise ValueError(f"PDF 无页面: {pdf_path}")

    page = doc[0]
    before = _measure_page_whitespace(page, fitz, dpi=200)
    if before["empty"] or before["ink_rect_pt"] is None:
        doc.close()
        raise ValueError(f"PDF 页面无可见内容，无法裁切: {pdf_path}")

    orig_rect = page.rect
    ink = before["ink_rect_pt"]
    target_pdf = out_pdf or pdf_path
    tmp_pdf = target_pdf.with_suffix(".trim_tmp.pdf")
    engine = "pdfCropMargins"

    try:
        from pdfCropMargins import crop as pcm_crop  # type: ignore

        doc.close()
        pcm_crop(
            ["-p", "0", "-a", f"-{pad_pt}", "-c", "m", "-o", str(tmp_pdf), str(pdf_path)],
            string_io=True,
            quiet=True,
        )
        tmp_pdf.replace(target_pdf)
    except ImportError:
        engine = "pymupdf_fallback"
        new_rect = fitz.Rect(
            max(orig_rect.x0, ink.x0 - pad_pt),
            max(orig_rect.y0, ink.y0 - pad_pt),
            min(orig_rect.x1, ink.x1 + pad_pt),
            min(orig_rect.y1, ink.y1 + pad_pt),
        )
        out_doc = fitz.open()
        new_page = out_doc.new_page(width=new_rect.width, height=new_rect.height)
        new_page.show_pdf_page(new_page.rect, doc, 0, clip=new_rect)
        out_doc.save(str(tmp_pdf), deflate=True)
        out_doc.close()
        doc.close()
        tmp_pdf.replace(target_pdf)

    # 读回裁后指标并按需同步渲染 300 dpi PNG
    doc2 = fitz.open(str(target_pdf))
    page2 = doc2[0]
    after = _measure_page_whitespace(page2, fitz, dpi=150)
    after_rect = page2.rect
    png_path = None
    if sync_png:
        png_path = target_pdf.with_suffix(".png")
        pix = page2.get_pixmap(dpi=png_dpi, alpha=False)
        pix.save(str(png_path))
    doc2.close()
    return {
        "engine": engine,
        "pdf": str(target_pdf),
        "png": str(png_path) if png_path else None,
        "before_blank_area_pct": before["blank_area_pct"],
        "after_blank_area_pct": after["blank_area_pct"],
        "after_margins_pct": after["margins_pct"],
        "after_size_mm": [round(after_rect.width / PT_PER_MM, 1), round(after_rect.height / PT_PER_MM, 1)],
    }


def lint_pdf(
    pdf_path: Path,
    min_font_pt: float,
    max_width_mm: float,
    max_blank_area_pct: float = 22.0,
    max_single_margin_pct: float = 10.0,
) -> dict[str, Any]:
    try:
        import pymupdf as fitz  # type: ignore
    except ImportError:
        try:
            import fitz  # type: ignore
        except ImportError:
            return {
                "pdf_checked": False,
                "blocks": [],
                "warns": [{"rule": "pymupdf_missing", "detail": "未安装 pymupdf，跳过 PDF 矢量层检查；请人工打开成品图复核"}],
                "metrics": {},
            }

    blocks: list[dict[str, str]] = []
    warns: list[dict[str, str]] = []
    doc = fitz.open(str(pdf_path))
    if len(doc) == 0:
        return {"pdf_checked": True, "blocks": [{"rule": "empty_pdf", "detail": "PDF 无页面"}], "warns": [], "metrics": {}}

    page = doc[0]
    w_mm = page.rect.width / PT_PER_MM
    h_mm = page.rect.height / PT_PER_MM
    aspect = w_mm / h_mm if h_mm > 0 else 0.0

    if w_mm < 20.0 or w_mm > max_width_mm + 0.5:
        blocks.append({"rule": "canvas_size", "detail": f"画布宽 {w_mm:.1f} mm 超出合理范围 [20, {max_width_mm:.0f}] mm"})
    if aspect < 0.35 or aspect > 3.0:
        warns.append({"rule": "canvas_aspect", "detail": f"画布宽高比 {aspect:.2f} 异常（{w_mm:.1f}×{h_mm:.1f} mm）"})

    ws = _measure_page_whitespace(page, fitz, dpi=150)
    if not ws["empty"]:
        m_pct = ws["margins_pct"]
        over_sides = [f"{k}={v:.1f}%" for k, v in m_pct.items() if v > max_single_margin_pct]
        if ws["blank_area_pct"] > max_blank_area_pct or over_sides:
            blocks.append({
                "rule": "no_excessive_whitespace",
                "detail": (
                    f"四周无效白边超标（外框空白面积 {ws['blank_area_pct']:.1f}% > {max_blank_area_pct:.0f}%，"
                    f"四边 L:{m_pct['left']}% R:{m_pct['right']}% T:{m_pct['top']}% B:{m_pct['bottom']}%）；"
                    "请收紧绘图外边距或执行 --trim --sync-png 无损去白边（保留 4 pt 呼吸边）"
                ),
            })

    tdict = page.get_text("dict")
    spans: list[dict[str, Any]] = []
    for blk in tdict.get("blocks", []):
        if blk.get("type") != 0:
            continue
        for ln in blk.get("lines", []):
            line_text = "".join(sp.get("text", "") for sp in ln.get("spans", [])).strip()
            if not line_text:
                continue
            x0, y0, x1, y1 = ln["bbox"]
            max_sz = max((float(sp.get("size", 0)) for sp in ln.get("spans", [])), default=0.0)
            spans.append({"text": line_text, "size": max_sz, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "raw_spans": ln.get("spans", [])})

    if not spans:
        blocks.append({"rule": "no_text_layer", "detail": "PDF 缺少可编辑文字层（可能被转曲线或纯栅格导出）"})

    min_found = None
    small_texts = []
    non_sans = set()
    cjk_hits = []
    footnote_hits = []
    legend_axis_hits = []
    seen_legend_axis: set[tuple[str, str]] = set()
    custom_metric_hits = []

    for item in spans:
        txt = item["text"]
        for cat, matched in _match_all_nonstandard_canvas_text(txt):
            key = (cat, matched.lower())
            if key not in seen_legend_axis:
                seen_legend_axis.add(key)
                legend_axis_hits.append(f"[{cat}] {txt[:80]}")
        for rx in FOOTNOTE_PATTERNS:
            if rx.search(txt):
                footnote_hits.append(txt[:80])
                break
        for rx in CUSTOM_METRIC_WARN_PATTERNS:
            if rx.search(txt):
                custom_metric_hits.append(txt[:80])
                break
        # Bottom 12% long explanatory prose line
        if item["y1"] >= page.rect.height * 0.88 and len(txt) >= 52:
            footnote_hits.append(f"画布底部长说明文字: {txt[:80]}")
        if CJK_RX.search(txt):
            cjk_hits.append(txt[:40])
        for sp in item["raw_spans"]:
            stxt = sp.get("text", "").strip()
            if not stxt:
                continue
            sz = float(sp.get("size", 0.0))
            if sz > 0 and (min_found is None or sz < min_found):
                min_found = sz
            if 0 < sz < min_font_pt:
                small_texts.append(f"{stxt[:24]} ({sz:.1f}pt)")
            font_name = re.sub(r"^[A-Z]{6}\+", "", str(sp.get("font", ""))).lower()
            font_base = re.sub(r"[-_ ,](bold|italic|regular|oblique|medium|light|mt|ps).*$", "", font_name)
            if font_base and not any(w in font_base for w in SANS_WHITELIST) and "symbol" not in font_base:
                non_sans.add(str(sp.get("font", "")))

    # 拼接垂直紧邻两行（捕获折行的 plot legend 标题，如 Mean / logCP10K）
    ordered_spans = sorted(spans, key=lambda s: (round(s["y0"], 1), round(s["x0"], 1)))
    for idx, a in enumerate(ordered_spans):
        amid = 0.5 * (a["x0"] + a["x1"])
        for b in ordered_spans[idx + 1:]:
            vgap = b["y0"] - a["y1"]
            if vgap > max(a["size"], b["size"], 6.0) * 1.1:
                break
            if vgap < -2.0 or abs(a["size"] - b["size"]) > 1.0:
                continue
            bmid = 0.5 * (b["x0"] + b["x1"])
            if abs(a["x0"] - b["x0"]) <= 18.0 or abs(amid - bmid) <= 18.0:
                joined = f"{a['text']} {b['text']}"
                for cat, matched in _match_all_nonstandard_canvas_text(joined):
                    key = (cat, matched.lower())
                    if key not in seen_legend_axis:
                        seen_legend_axis.add(key)
                        legend_axis_hits.append(f"[{cat}] {joined[:80]}")
                break

    if small_texts:
        blocks.append({"rule": "min_font_size", "detail": f"存在小于 {min_font_pt:.1f} pt 的文字: {', '.join(small_texts[:5])}"})
    if footnote_hits:
        blocks.append({"rule": "no_canvas_method_footnote", "detail": f"画布内疑似存在方法/阈值注脚或后端词: {' ; '.join(footnote_hits[:3])}"})
    if legend_axis_hits:
        blocks.append({"rule": "no_nonstandard_plot_legend_or_axis_text", "detail": f"图内 plot legend / 坐标轴 / 分面出现非 CNS 规范文案: {' ; '.join(legend_axis_hits[:4])}"})
    if non_sans:
        warns.append({"rule": "sans_serif_font", "detail": f"检测到非无衬线字体: {', '.join(sorted(non_sans)[:4])}"})
    if cjk_hits:
        warns.append({"rule": "english_canvas", "detail": f"图面检测到中文字符: {', '.join(cjk_hits[:3])}"})
    if custom_metric_hits:
        warns.append({"rule": "check_custom_metric", "detail": f"检测到疑似自定义复合指标标签，请核实是否有顶刊文献背书: {' ; '.join(custom_metric_hits[:3])}"})

    doc.close()
    return {
        "pdf_checked": True,
        "blocks": blocks,
        "warns": warns,
        "metrics": {
            "width_mm": round(w_mm, 1),
            "height_mm": round(h_mm, 1),
            "text_lines": len(spans),
            "min_font_pt": round(min_found, 2) if min_found is not None else None,
            "blank_area_pct": ws["blank_area_pct"],
            "margins_pct": ws["margins_pct"],
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="轻量科研图件 PDF 与绘图脚本质检器（含无损去白边）")
    ap.add_argument("pdf", type=Path, help="待检查的导出 PDF 文件")
    ap.add_argument("--code", type=Path, help="可选：生成该 PDF 的 R/Python 绘图脚本")
    ap.add_argument("--min-font", type=float, default=6.8, help="最小字号门禁（pt，默认 6.8）")
    ap.add_argument("--max-width", type=float, default=174.0, help="最大画布宽（mm，默认 174）")
    ap.add_argument("--max-blank-area", type=float, default=22.0, help="四周外框最大空白面积占比（%%，默认 22）")
    ap.add_argument("--max-margin", type=float, default=10.0, help="任一单边最大白边占比（%%，默认 10）")
    ap.add_argument("--trim", action="store_true", help="质检前原地无损紧裁 PDF 多余白边（保留均匀呼吸边与矢量文字层）")
    ap.add_argument("--pad-pt", type=float, default=4.0, help="--trim 保留的四边均匀呼吸边距（pt，默认 4.0）")
    ap.add_argument("--sync-png", action="store_true", help="配合 --trim 使用：同步从紧裁后的 PDF 渲染 300 dpi PNG")
    ap.add_argument("--json", action="store_true", help="输出 JSON 格式报告")
    args = ap.parse_args()

    if not args.pdf.is_file():
        print(f"FAIL: 找不到 PDF 文件 {args.pdf}", file=sys.stderr)
        sys.exit(2)

    trim_info = None
    if args.trim:
        trim_info = trim_pdf_whitespace(args.pdf, pad_pt=args.pad_pt, sync_png=args.sync_png)

    all_blocks: list[dict[str, str]] = []
    all_warns: list[dict[str, str]] = []

    if args.code:
        if not args.code.is_file():
            print(f"FAIL: 找不到脚本文件 {args.code}", file=sys.stderr)
            sys.exit(2)
        cb, cw = lint_source(args.code)
        all_blocks.extend(cb)
        all_warns.extend(cw)

    pdf_res = lint_pdf(args.pdf, args.min_font, args.max_width, args.max_blank_area, args.max_margin)
    all_blocks.extend(pdf_res["blocks"])
    all_warns.extend(pdf_res["warns"])

    gate = "BLOCK" if all_blocks else ("ALLOW" if pdf_res["pdf_checked"] else "DEGRADED")
    report = {
        "target": str(args.pdf),
        "gate": gate,
        "pdf_checked": pdf_res["pdf_checked"],
        "metrics": pdf_res["metrics"],
        "trim": trim_info,
        "blocks": all_blocks,
        "warnings": all_warns,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"[{gate}] {args.pdf.name} | metrics={report['metrics']}")
        for b in all_blocks:
            print(f"  BLOCK [{b['rule']}]: {b['detail']}")
        for w in all_warns:
            print(f"  WARN  [{w['rule']}]: {w['detail']}")

    sys.exit(2 if gate == "BLOCK" else 0)


if __name__ == "__main__":
    main()
