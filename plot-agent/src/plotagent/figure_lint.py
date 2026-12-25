"""科研绘图风格合同门禁：只读矢量层、最终渲染像素和源码，不调用模型。

设计前提
--------
文字语义、字号和对象关系主要来自成品矢量层与源码；画布占用、边界接触等
最终可见事实来自确定性低分辨率渲染。因此这里的全部检查仍是确定性的：同一输入
永远给同一结论，无模型、无 token、无网络。
需要"看"的只剩两件事——科学语义是否正确、整体观感是否协调——那两件事交给
有读图能力的宿主 Agent 或用户本人，不在本模块范围内。

分档
----
tier1  确定性硬门禁。任一 FAIL 即不允许标记通过。
tier2  几何判断。默认只报告不拦截，逐条实证后才可提升为硬门禁。

命门约束
--------
R 侧必须用 cairo_pdf 或 svglite 出图；一旦使用 showtext，全部字形会被转成矢量
轮廓，文字层消失，本模块的检查全部失效。matplotlib 侧必须设 pdf.fonttype = 42。
本模块会主动检测这两种情况并直接判致命错误，而不是静默返回"全部通过"。
"""

from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Iterable, Sequence

import pymupdf

from .paths import package_data

PT_PER_MM = 72.0 / 25.4

# 中日韩字符：统一表意文字、扩展A、兼容表意文字、中日韩符号标点、全角形式
CJK_PATTERN = re.compile(
    "[一-鿿㐀-䶿豈-﫿　-〿＀-￯]"
)

# 无衬线字体白名单，按 basename 匹配（PDF 内字体名常带子集前缀和样式后缀）
SANS_WHITELIST = (
    "arial", "helvetica", "liberationsans", "nimbussans", "dejavusans",
    "freesans", "calibri", "roboto", "opensans", "lato", "sourcesanspro",
)

# 源码侧禁止项：正则 -> (规则名, 说明)
CODE_FORBIDDEN = (
    (re.compile(r"\b(library|require)\s*\(\s*[\"']?showtext[\"']?\s*\)"), "code_no_showtext",
     "源码加载 showtext ；它会把字形转成矢量轮廓，文字层消失，门禁全部失效"),
    (re.compile(r"showtext_auto\s*\("), "code_no_showtext",
     "源码调用 showtext_auto() ；同上，会摧毁文字层"),
)

# 图内 plot legend / 坐标轴 / 分面标题非 CNS 规范文案硬门禁（PDF 矢量层与源码双端生效）
# 注意：允许合法生物符号如 CD4+ T cells、EPCAM+ cells、H&E + stroma、ln(CP10K + 1)，
# 也允许 plotmath 渲染后提取为 "log2 fold change" 的标准下标写法；只拦截明确违规的脚本拼接串、内部缩写、
# 误差棒/排序/作者年份/样本比例括号与单位冲突。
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
    (
        "raw_database_pathway_id",
        re.compile(r"\b(?:HALLMARK|GOBP|GOMF|GOCC|KEGG|REACTOME|BIOCARTA|PID)_[A-Z0-9_]{3,}\b"),
    ),
    (
        "backend_snake_case_field",
        re.compile(
            r"\b(?:avg_log2FC|p_val_adj|padj_val|pct_expr|cell_prop|seurat_clusters|subcluster_id|cluster_id|donor_id|sample_type)\b",
            re.I,
        ),
    ),
    (
        "software_or_pipeline_label_on_canvas",
        re.compile(
            r"\b(?:CellChat|Seurat|WGCNA|hdWGCNA|SCENIC|pySCENIC|CopyKAT|inferCNV|LIANA|NicheNet|Monocle\d*|Harmony)\s+"
            r"(?:pathway|signaling|calls?|clusters?|modules?|regulons?|interactions?|pseudotime|umap|analysis|results?|plot|heatmap|dotplot)\b",
            re.I,
        ),
    ),
    (
        "top_n_filter_count_on_canvas",
        re.compile(
            r"^Top\s+\d+\s+(?:enriched|differentially|upregulated|downregulated|significant|marker|prioritized|non-responder|responder|candidate|ranked|target|ligand|pathway|regulon|module|feature|gene)s?\b",
            re.I,
        ),
    ),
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


REPORT_STYLE_TITLE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "report_sentence_title_opener",
        re.compile(
            r"^(?:Comparison|Distribution|Differential\s+expression|Correlation|Association|"
            r"Enrichment\s+analysis|Analysis|Overview|Landscape|Summary|Evaluation|Validation|"
            r"Profiling|Characterization)\s+(?:of|between|across|in)\b",
            re.I,
        ),
    ),
    (
        "top_n_report_title",
        re.compile(r"^Top\s+\d+\s+(?:enriched|differentially|upregulated|downregulated|significant|marker)\b", re.I),
    ),
    (
        "report_style_title_suffix",
        re.compile(
            r"\b(?:proportion|expression|enrichment|abundance|pathway|subcluster)\s+"
            r"(?:comparison|analysis|overview|landscape|distribution)\s*$",
            re.I,
        ),
    ),
    (
        "sample_size_in_title",
        re.compile(r"\(\s*n\s*=\s*\d+", re.I),
    ),
    (
        "vs_shorthand_in_title",
        re.compile(r"\bvs\.?\b", re.I),
    ),
)


def _match_report_style_title(text: str) -> list[tuple[str, str]]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    hits: list[tuple[str, str]] = []
    for category, pattern in REPORT_STYLE_TITLE_PATTERNS:
        m = pattern.search(cleaned)
        if m:
            hits.append((category, m.group(0)))
    return hits


# 单主估计值反过度防御森林图门禁：同时暴露未校正（Raw r/ρ、Unadjusted/Crude OR/HR）与校正
# （Partial r/ρ、Adjusted OR/HR）表头或图例时阻断。严格要求效果量后缀，避免误伤 Raw reads、
# Partial response、BH-adjusted P 等常规表达。
DEFENSIVE_RAW_ESTIMATE_PATTERN = re.compile(
    r"\b(?:raw(?:\s*(?:ρ|β)|\s+(?:rho|r|or|hr|beta|corr(?:elation)?|estimate))"
    r"|unadj(?:usted|\.)?(?:\s*(?:ρ|β)|\s+(?:rho|r|or|hr|beta|corr(?:elation)?|estimate|model|coef(?:ficient)?))"
    r"|crude(?:\s*(?:ρ|β)|\s+(?:rho|r|or|hr|beta|estimate|model)))\b",
    re.I,
)
DEFENSIVE_ADJUSTED_ESTIMATE_PATTERN = re.compile(
    r"\b(?:partial(?:\s*(?:ρ|β)|\s+(?:rho|r|beta|corr(?:elation)?|estimate))"
    r"|adj(?:usted|\.)?(?:\s*(?:ρ|β)|\s+(?:rho|r|or|hr|beta|corr(?:elation)?|estimate|model|coef(?:ficient)?)))\b",
    re.I,
)


def _find_dual_raw_adjusted_hits(texts: Sequence[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    raw_hits: list[dict[str, Any]] = []
    adj_hits: list[dict[str, Any]] = []
    seen_raw: set[str] = set()
    seen_adj: set[str] = set()
    for item in texts:
        cleaned = " ".join(str(item.get("text", "")).split())
        if not cleaned:
            continue
        m_raw = DEFENSIVE_RAW_ESTIMATE_PATTERN.search(cleaned)
        if m_raw:
            tok = m_raw.group(0).lower()
            if tok not in seen_raw:
                seen_raw.add(tok)
                raw_hits.append({**item, "text": cleaned[:100], "matched": m_raw.group(0)})
        m_adj = DEFENSIVE_ADJUSTED_ESTIMATE_PATTERN.search(cleaned)
        if m_adj:
            tok = m_adj.group(0).lower()
            if tok not in seen_adj:
                seen_adj.add(tok)
                adj_hits.append({**item, "text": cleaned[:100], "matched": m_adj.group(0)})
    return raw_hits, adj_hits


def _paired_sameline_runs(runs: Sequence[TextRun]) -> list[tuple[str, TextRun]]:
    """拼接同一基线紧邻、字号相近的两个 span（如 plotmath 分拆的 'Raw ' + italic('ρ')）。"""
    pairs: list[tuple[str, TextRun]] = []
    by_page: dict[int, list[TextRun]] = {}
    for r in runs:
        if r.text.strip() and _is_horizontal(r):
            by_page.setdefault(r.page, []).append(r)
    for page_runs in by_page.values():
        ordered = sorted(page_runs, key=lambda r: (round(r.bbox[1], 1), round(r.bbox[0], 1)))
        for idx, a in enumerate(ordered):
            for b in ordered[idx + 1:]:
                if abs(a.size - b.size) > 1.5 or not _same_row(a, b):
                    continue
                gap = b.bbox[0] - a.bbox[2]
                if -2.0 <= gap <= max(a.size, b.size) * 0.8:
                    pairs.append((f"{a.text.strip()} {b.text.strip()}", a))
    return pairs


def _paired_multiline_runs(runs: Sequence[TextRun]) -> list[tuple[str, TextRun]]:
    """拼接垂直紧邻、同列且字号相近的两行文本（如折行后的 plot legend 标题 Mean / logCP10K）。"""
    pairs: list[tuple[str, TextRun]] = []
    by_page: dict[int, list[TextRun]] = {}
    for r in runs:
        if r.text.strip():
            by_page.setdefault(r.page, []).append(r)
    for page_runs in by_page.values():
        ordered = sorted(page_runs, key=lambda r: (round(r.bbox[1], 1), round(r.bbox[0], 1)))
        for idx, a in enumerate(ordered):
            ax0, ay0, ax1, ay1 = a.bbox
            amid = 0.5 * (ax0 + ax1)
            for b in ordered[idx + 1:]:
                bx0, by0, bx1, by1 = b.bbox
                vgap = by0 - ay1
                if vgap > max(a.size, b.size) * 1.1:
                    break
                if vgap < -2.0 or abs(a.size - b.size) > 1.0:
                    continue
                bmid = 0.5 * (bx0 + bx1)
                if abs(ax0 - bx0) <= 18.0 or abs(amid - bmid) <= 18.0:
                    pairs.append((f"{a.text.strip()} {b.text.strip()}", a))
                    break
    return pairs


# 源码侧审美启发式：只报告，不进硬门。定量色板里的显式 jet/rainbow，以及
# axis/title/tick/legend 的全局机械加粗，都能确定拦截；单个 panel 字母加粗不在此列。
SOURCE_HEURISTICS = (
    (re.compile(
        r"""(?:cmap|colormap|cmap_name)\s*=\s*['"](?:jet|rainbow)['"]""",
        re.I,
    ), "code_no_jet_rainbow",
     "定量色板出现显式 jet/rainbow"),
    (re.compile(r"""get_cmap\(\s*['"](?:jet|rainbow)['"]""", re.I),
     "code_no_jet_rainbow",
     "定量色板出现显式 jet/rainbow"),
    (re.compile(r"""\bcm\.(?:jet|rainbow)\b""", re.I),
     "code_no_jet_rainbow",
     "定量色板出现显式 jet/rainbow"),
    (re.compile(r"""\brainbow\s*\(""", re.I),
     "code_no_jet_rainbow",
     "定量色板出现显式 jet/rainbow"),
    (re.compile(
        r"""scale_(?:fill|color|colour)_gradientn\([^;\n]*(?:rainbow|jet)""",
        re.I,
    ), "code_no_jet_rainbow",
     "定量色板出现显式 jet/rainbow"),
    (re.compile(
        r"""['"](?:axes\.labelweight|axes\.titleweight|font\.weight)['"]\s*\]?\s*[=:]\s*['"]bold['"]"""
    ), "code_no_mechanical_bold",
     "axis/title/tick/legend 出现全局机械加粗默认"),
    (re.compile(
        r"""(?:axes\.labelweight|axes\.titleweight|font\.weight)\s*['"]?\s*\]?\s*[=:]\s*['"]bold['"]"""
    ), "code_no_mechanical_bold",
     "axis/title/tick/legend 出现全局机械加粗默认"),
    (re.compile(
        r"""(?:axis\.text(?:\.[xy])?|axis\.title(?:\.[xy])?|plot\.title|legend\.(?:text|title)|(?<![\w.])text)\s*=\s*element_text\([^)]*face\s*=\s*['"]bold"""
    ), "code_no_mechanical_bold",
     "axis/title/tick/legend 出现全局机械加粗默认"),
)


@dataclass
class StyleProfile:
    """风格合同的可配置阈值。默认按最终发表尺寸验收。"""

    name: str
    min_font_pt: float
    max_font_pt: float
    title_max_chars: int
    # 图内任何一行文字的字符数上限，用于拦 caption 式说明
    line_max_chars: int
    canvas_min_mm: float
    canvas_max_mm: float
    overlap_ratio_threshold: float = 0.25
    # 同排刻度标签之间的最小净间距。相邻标签重叠为 0 但贴在一起同样不可读，
    # 例如 "25 50 75" 挤成 "255075"，只靠重叠比例检测不出来。
    min_label_gap_pt: float = 2.0
    # 单条文字宽度占画布宽度的上限。超过说明标签吃掉了绘图区。
    max_label_width_ratio: float = 0.5
    # 同列上下相邻文字允许的纵向重叠，按字号比例计。
    # bbox 含升降部，正常行距本身会有极小负间距（12pt 实测约 -0.43pt）；
    # 超过该比例说明是两块不同文字真的压在一起（实测 -2.4pt 即为标签碰撞）。
    max_row_overlap_ratio: float = 0.15
    # 最终可见内容在任一轴向上都不能退化成贴边窄条。该规则不以墨水面积判断，
    # 而以可见内容 bbox 的跨度判断，因此不会误伤稀疏散点图或网络图。
    min_content_span_ratio: float = 0.20
    # 防止四周残留大面积无效白边（影响组图排版与组会汇报信息密度）
    max_blank_area_ratio: float = 0.22
    max_single_margin_ratio: float = 0.10
    # 画布仅限制宽度会放过极端细长页面；科研单图数字母版保留宽松范围，
    # 但拒绝明显由 viewport / 导出尺寸错误造成的异常长宽比。
    min_canvas_aspect_ratio: float = 0.35
    max_canvas_aspect_ratio: float = 3.0
    # 文字即使没有越出 MediaBox，只要字形框贴到边界也存在实际裁切风险。
    canvas_edge_clearance_pt: float = 1.0


def _load_rulebook() -> dict[str, Any]:
    return json.loads(package_data("visual_rulebook.json").read_text(encoding="utf-8"))


def _profile_from_rulebook(name: str, values: dict[str, Any]) -> StyleProfile:
    widths = values.get("column_widths_mm", [])
    return StyleProfile(
        name=name,
        min_font_pt=float(values["min_pt"]),
        max_font_pt=float(values["max_pt"]),
        title_max_chars=40,
        line_max_chars=48,
        canvas_min_mm=20.0,
        canvas_max_mm=(max(float(width) for width in widths) + 0.1) if widths else 300.0,
    )


_RULEBOOK = _load_rulebook()
PROFILE_JOURNAL_FINAL = _profile_from_rulebook("journal_final", _RULEBOOK["journal_final"])
PROFILE_CELL_FINAL = PROFILE_JOURNAL_FINAL
PROFILE_A4_READING = PROFILE_JOURNAL_FINAL
PROFILE_PRESENTATION = (
    _profile_from_rulebook("presentation", _RULEBOOK["presentation"])
    if "presentation" in _RULEBOOK else None
)
PROFILES: dict[str, StyleProfile] = {
    "paper": PROFILE_JOURNAL_FINAL,
    "cell_final": PROFILE_JOURNAL_FINAL,
    "journal_final": PROFILE_JOURNAL_FINAL,
}
if PROFILE_PRESENTATION is not None:
    PROFILES["presentation"] = PROFILE_PRESENTATION


def profile_for_name(name: str) -> StyleProfile:
    try:
        return PROFILES[name]
    except KeyError as exc:
        if name == "presentation":
            raise ValueError("visual_rulebook.json must define a presentation profile") from exc
        raise ValueError(f"unknown lint profile: {name}") from exc


@dataclass
class Finding:
    rule: str
    tier: int
    status: str  # PASS / FAIL / FATAL / REVIEW
    message: str
    locations: list[dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------- 几何

def quad_to_poly(q: pymupdf.Quad) -> list[tuple[float, float]]:
    """把 PyMuPDF Quad 转成角点列表（顺序沿边，可直接当凸多边形用）。"""
    return [(q.ul.x, q.ul.y), (q.ur.x, q.ur.y), (q.lr.x, q.lr.y), (q.ll.x, q.ll.y)]


def _poly_area(poly: Sequence[tuple[float, float]]) -> float:
    s = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return abs(s) / 2.0


def _clip_polygon(subject: list[tuple[float, float]],
                  clip: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    """Sutherland-Hodgman 凸多边形裁剪，用于求两个有向矩形的真实相交面积。"""

    def inside(p, a, b):
        # 叉积判定 p 在有向边 a->b 的左侧（含边上）
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= -1e-9

    def intersect(p1, p2, a, b):
        x1, y1 = p1
        x2, y2 = p2
        x3, y3 = a
        x4, y4 = b
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(den) < 1e-12:
            return p2
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))

    # 保证裁剪多边形逆时针
    clip = list(clip)
    if _signed_area(clip) < 0:
        clip = clip[::-1]

    output = list(subject)
    n = len(clip)
    for i in range(n):
        a, b = clip[i], clip[(i + 1) % n]
        if not output:
            break
        inp, output = output, []
        for j in range(len(inp)):
            cur, prev = inp[j], inp[j - 1]
            if inside(cur, a, b):
                if not inside(prev, a, b):
                    output.append(intersect(prev, cur, a, b))
                output.append(cur)
            elif inside(prev, a, b):
                output.append(intersect(prev, cur, a, b))
    return output


def _signed_area(poly: Sequence[tuple[float, float]]) -> float:
    s = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return s / 2.0


def overlap_ratio(poly_a: Sequence[tuple[float, float]],
                  poly_b: Sequence[tuple[float, float]]) -> float:
    """相交面积占较小者的比例。两个有向矩形都当凸多边形处理。"""
    if len(poly_a) < 3 or len(poly_b) < 3:
        return 0.0
    area_a, area_b = _poly_area(poly_a), _poly_area(poly_b)
    smaller = min(area_a, area_b)
    if smaller <= 0:
        return 0.0
    inter = _clip_polygon(list(poly_a), poly_b)
    if len(inter) < 3:
        return 0.0
    return _poly_area(inter) / smaller


# ---------------------------------------------------------------- 抽取

@dataclass
class TextRun:
    text: str
    size: float
    font: str
    bbox: tuple[float, float, float, float]
    direction: tuple[float, float]
    quad: list[tuple[float, float]]
    glyph_quads: list[tuple[str, list[tuple[float, float]]]]
    page: int
    seqno: int | None = None


def _trace_seqno(
    span: dict[str, Any], trace_spans: Sequence[dict[str, Any]]
) -> int | None:
    """按首个非空字符的字形、原点、字体和字号匹配 PDF 绘制顺序。

    ``rawdict`` 提供可靠的文字几何但没有绘制序号；``get_texttrace`` 恰好相反。
    两者以首个真实字形原点连接后，才能判断一条底层线是否已被后绘制的不透明
    标签底板遮住。匹配失败时返回 ``None``，门禁按保守路径继续报告相交。
    """
    chars = [char for char in span.get("chars", []) if str(char.get("c", "")).strip()]
    if not chars:
        return None
    first = chars[0]
    expected_char = str(first.get("c", ""))
    expected_origin = tuple(first.get("origin", ()))
    expected_font = _norm_font(str(span.get("font", "")))
    expected_size = float(span.get("size", 0.0))
    matches: list[int] = []
    for trace in trace_spans:
        if abs(float(trace.get("size", 0.0)) - expected_size) > 0.05:
            continue
        if _norm_font(str(trace.get("font", ""))) != expected_font:
            continue
        for codepoint, _glyph, origin, _bbox in trace.get("chars", ()):
            try:
                character = chr(int(codepoint))
            except (TypeError, ValueError, OverflowError):
                continue
            if not character.strip():
                continue
            if character != expected_char or len(expected_origin) != 2:
                break
            if (
                abs(float(origin[0]) - float(expected_origin[0])) <= 0.6
                and abs(float(origin[1]) - float(expected_origin[1])) <= 0.6
            ):
                matches.append(int(trace.get("seqno", 0)))
            break
    return max(matches) if matches else None


def extract_runs(doc: pymupdf.Document) -> list[TextRun]:
    """按 span 抽取文字，并为每个 span 重建紧致有向矩形。"""
    runs: list[TextRun] = []
    for pno, page in enumerate(doc):
        raw = page.get_text("rawdict")
        trace_spans = page.get_texttrace()
        for block in raw.get("blocks", []):
            for line in block.get("lines", []):
                direction = tuple(line.get("dir", (1.0, 0.0)))
                for span in line.get("spans", []):
                    chars = span.get("chars", [])
                    text = "".join(c.get("c", "") for c in chars)
                    if not text.strip():
                        continue
                    # 只用非空白字符还原紧致有向矩形；轴对齐 bbox 对旋转文字会虚胖，
                    # 直接用它做重叠检测会把相邻的斜排标签误判为重叠。
                    solid = [c for c in chars if c.get("c", "").strip()]
                    quad = pymupdf.recover_span_quad(direction, span, solid or None)
                    glyph_quads = [
                        (
                            str(char.get("c", "")),
                            quad_to_poly(pymupdf.recover_char_quad(direction, span, char)),
                        )
                        for char in solid
                    ]
                    runs.append(TextRun(
                        text=text,
                        size=float(span.get("size", 0.0)),
                        font=str(span.get("font", "")),
                        bbox=tuple(span.get("bbox", (0, 0, 0, 0))),
                        direction=direction,
                        quad=quad_to_poly(quad),
                        glyph_quads=glyph_quads,
                        page=pno,
                        seqno=_trace_seqno(span, trace_spans),
                    ))
    return runs


# ---------------------------------------------------------------- 规则

def _norm_font(name: str) -> str:
    base = name.split("+")[-1]
    return re.sub(r"[^a-z]", "", base.lower())


def _is_horizontal(r: "TextRun") -> bool:
    return abs(r.direction[0] - 1.0) < 1e-6 and abs(r.direction[1]) < 1e-6


def _has_label_content(r: "TextRun") -> bool:
    """是否是需要参加文字几何检查的标签。

    生存曲线的删失标记可能以 ``|`` 字形写入 PDF 文字层。它们是数据标记，不是
    标签；若参与标签间距和文字重叠计算，会把密集删失标记误报成文字碰撞。
    这里只排除已由真实 KM 图确认的纯竖线形态，不能把 ``***`` 等显著性标记一并
    排除，否则会漏掉真正的符号重叠与裁切。
    """
    compact = re.sub(r"\s+", "", r.text)
    return bool(compact) and set(compact) != {"|"}


def _aligned_label_spans(runs: Sequence["TextRun"], min_group: int = 3) -> set[int]:
    """找出成组对齐的刻度标签，返回其 id 集合。

    坐标轴刻度标签的特征是同字号、同一侧边缘对齐、且成组出现。
    GO term 这类合法数据标签会落在这里，因此不能按"长文字"判为说明性文字。
    """
    groups: dict[tuple, list["TextRun"]] = {}
    for r in runs:
        if not _is_horizontal(r):
            continue
        size = round(r.size, 1)
        # 右对齐（y 轴标签）与左对齐（图例标签）分别成组
        groups.setdefault(("right", r.page, size, round(r.bbox[2], 0)), []).append(r)
        groups.setdefault(("left", r.page, size, round(r.bbox[0], 0)), []).append(r)
    aligned: set[int] = set()
    for members in groups.values():
        if len(members) >= min_group:
            aligned.update(id(m) for m in members)
    return aligned


def _same_row(a: "TextRun", b: "TextRun", min_ratio: float = 0.5) -> bool:
    """两个水平 span 是否视觉上处于同一排。

    按纵向区间重叠比例判断，而不是要求基线完全相同。ggrepel 这类自动避让会把
    标签放在略有高低差的位置，人眼仍然看作同一排，硬比基线会漏判。
    """
    ay0, ay1 = a.bbox[1], a.bbox[3]
    by0, by1 = b.bbox[1], b.bbox[3]
    inter = min(ay1, by1) - max(ay0, by0)
    if inter <= 0:
        return False
    return inter / min(ay1 - ay0, by1 - by0) >= min_ratio


def _row_collisions(runs: Sequence["TextRun"], max_overlap_ratio: float) -> list[dict[str, Any]]:
    """同列上下相邻文字纵向压叠过多的成对结果。

    折行标签的行距本身会产生极小负间距，属正常；但当不同标签的文字块真的压在一起时，
    读者无法判断哪一行属于哪个标签。按字号比例设阈值即可把两者分开。
    """
    cols: dict[tuple, list["TextRun"]] = {}
    for r in runs:
        if _is_horizontal(r):
            cols.setdefault((r.page, round(r.size, 1)), []).append(r)

    hits: list[dict[str, Any]] = []
    for (page, size), members in cols.items():
        members = sorted(members, key=lambda m: m.bbox[1])
        limit = -max_overlap_ratio * size
        for a, b in zip(members, members[1:]):
            # 只比较横向有交集的（即同一列标签），否则是不相干的两处文字
            if min(a.bbox[2], b.bbox[2]) - max(a.bbox[0], b.bbox[0]) <= 0:
                continue
            gap = b.bbox[1] - a.bbox[3]
            if gap < limit:
                hits.append({
                    "page": page, "size_pt": size, "gap_pt": round(gap, 2),
                    "limit_pt": round(limit, 2), "upper": a.text[:24], "lower": b.text[:24],
                })
    hits.sort(key=lambda d: d["gap_pt"])
    return hits


def _crowded_label_pairs(runs: Sequence["TextRun"], min_gap_pt: float) -> list[dict[str, Any]]:
    """同排、同字号的水平标签之间净间距过小的成对结果。

    重叠比例为 0 但贴在一起的相邻标签同样不可读，必须单独检测净间距。
    注意 PyMuPDF 会把同字体、同基线的相邻文字合并成一个 span，因此完全贴合的
    刻度标签可能根本不以两个 span 出现；这条规则覆盖的是仍然分属两个 span 的情况。
    """
    groups: dict[tuple, list["TextRun"]] = {}
    for r in runs:
        if _is_horizontal(r):
            groups.setdefault((r.page, round(r.size, 1)), []).append(r)

    crowded: list[dict[str, Any]] = []
    for (page, size), members in groups.items():
        members = sorted(members, key=lambda m: m.bbox[0])
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                if not _same_row(a, b):
                    continue
                gap = b.bbox[0] - a.bbox[2]
                if gap < min_gap_pt:
                    crowded.append({
                        "page": page, "size_pt": size, "gap_pt": round(gap, 2),
                        "a": a.text[:24], "b": b.text[:24],
                    })
    crowded.sort(key=lambda d: d["gap_pt"])
    return crowded


def _inset_quad(
    poly: Sequence[tuple[float, float]],
    *,
    horizontal_fraction: float = 0.12,
    vertical_fraction: float = 0.20,
) -> list[tuple[float, float]]:
    """收缩单个字形框，避免把仅擦过字体外框留白的线段误报为穿字。"""
    if len(poly) != 4:
        return list(poly)
    ul, ur, lr, ll = poly

    def point(u: float, v: float) -> tuple[float, float]:
        return (
            ul[0] + u * (ur[0] - ul[0]) + v * (ll[0] - ul[0]),
            ul[1] + u * (ur[1] - ul[1]) + v * (ll[1] - ul[1]),
        )

    left = horizontal_fraction
    right = 1.0 - horizontal_fraction
    top = vertical_fraction
    bottom = 1.0 - vertical_fraction
    return [point(left, top), point(right, top), point(right, bottom), point(left, bottom)]


def _orientation(a: tuple[float, float], b: tuple[float, float],
                 c: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _point_in_convex(point: tuple[float, float],
                     poly: Sequence[tuple[float, float]]) -> bool:
    signs = []
    for index, start in enumerate(poly):
        end = poly[(index + 1) % len(poly)]
        cross = _orientation(start, end, point)
        if abs(cross) > 1e-8:
            signs.append(cross > 0)
    return not signs or all(value == signs[0] for value in signs)


def _segments_intersect(a: tuple[float, float], b: tuple[float, float],
                        c: tuple[float, float], d: tuple[float, float]) -> bool:
    o1 = _orientation(a, b, c)
    o2 = _orientation(a, b, d)
    o3 = _orientation(c, d, a)
    o4 = _orientation(c, d, b)
    return (
        ((o1 > 1e-8 and o2 < -1e-8) or (o1 < -1e-8 and o2 > 1e-8))
        and ((o3 > 1e-8 and o4 < -1e-8) or (o3 < -1e-8 and o4 > 1e-8))
    )


def _segment_crosses_poly(start: tuple[float, float], end: tuple[float, float],
                          poly: Sequence[tuple[float, float]]) -> bool:
    if _point_in_convex(start, poly) or _point_in_convex(end, poly):
        return True
    return any(
        _segments_intersect(start, end, edge_start, poly[(index + 1) % len(poly)])
        for index, edge_start in enumerate(poly)
    )


def _stroke_segments(page: pymupdf.Page) -> list[dict[str, Any]]:
    """提取可见的直线描边；短刻度线不参与文字穿线门禁。"""
    segments: list[dict[str, Any]] = []
    for drawing in page.get_drawings():
        drawing_type = str(drawing.get("type", ""))
        if "s" not in drawing_type or drawing.get("color") is None:
            continue
        if float(drawing.get("stroke_opacity") or 1.0) <= 0:
            continue
        for item in drawing.get("items", []):
            candidates: list[tuple[pymupdf.Point, pymupdf.Point]] = []
            if item[0] == "l":
                candidates.append((item[1], item[2]))
            elif item[0] == "re":
                rect = item[1]
                corners = [rect.top_left, rect.top_right, rect.bottom_right, rect.bottom_left]
                candidates.extend((corners[index], corners[(index + 1) % 4]) for index in range(4))
            for first, second in candidates:
                start = (float(first.x), float(first.y))
                end = (float(second.x), float(second.y))
                length = ((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** 0.5
                if length < 4.0:
                    continue
                segments.append({
                    "start": start,
                    "end": end,
                    "length": length,
                    "width": float(drawing.get("width") or 0.0),
                    "seqno": int(drawing.get("seqno") or 0),
                })
    return segments


def _opaque_fill_regions(page: pymupdf.Page) -> list[dict[str, Any]]:
    """提取足以遮住底层描边的不透明填充 bbox，并保留绘制顺序。

    这里故意要求近乎完全不透明。半透明置信带、点或色块仍会让底层线可见，不能
    被当成文字底板。bbox 只在完整包含收缩后的字形时使用，因此圆点等复杂路径的
    外接框不会仅凭擦边就吞掉真实碰撞。
    """
    fills: list[dict[str, Any]] = []
    for drawing in page.get_drawings():
        drawing_type = str(drawing.get("type", ""))
        if "f" not in drawing_type or drawing.get("fill") is None:
            continue
        if float(drawing.get("fill_opacity") or 1.0) < 0.98:
            continue
        rect = drawing.get("rect")
        if rect is None or rect.is_empty or rect.is_infinite:
            continue
        fills.append({
            "rect": pymupdf.Rect(rect),
            "seqno": int(drawing.get("seqno") or 0),
        })
    return fills


def _poly_inside_rect(poly: Sequence[tuple[float, float]], rect: pymupdf.Rect) -> bool:
    return all(
        rect.x0 - 0.1 <= x <= rect.x1 + 0.1
        and rect.y0 - 0.1 <= y <= rect.y1 + 0.1
        for x, y in poly
    )


def _line_hidden_by_later_fill(
    segment: dict[str, Any],
    run: "TextRun",
    glyph_inner: Sequence[tuple[float, float]],
    fills: Sequence[dict[str, Any]],
) -> bool:
    """底层线若先被不透明底板遮住、再绘制文字，则最终像素中不存在穿字。"""
    if run.seqno is None:
        return False
    line_seqno = int(segment.get("seqno", 0))
    return any(
        line_seqno < int(fill["seqno"]) < run.seqno
        and _poly_inside_rect(glyph_inner, fill["rect"])
        for fill in fills
    )


def _text_line_collisions(doc: pymupdf.Document,
                          runs: Sequence["TextRun"]) -> list[dict[str, Any]]:
    """查找最终仍可见的直线描边穿过非空白字形内部的高置信碰撞。"""
    runs_by_page: dict[int, list[TextRun]] = {}
    for run in runs:
        if _has_label_content(run):
            runs_by_page.setdefault(run.page, []).append(run)

    collisions: list[dict[str, Any]] = []
    for page_number, page in enumerate(doc):
        segments = _stroke_segments(page)
        fills = _opaque_fill_regions(page)
        for run in runs_by_page.get(page_number, []):
            matched: set[tuple[float, float, float, float]] = set()
            for character, glyph_quad in run.glyph_quads:
                inner = _inset_quad(glyph_quad)
                xs = [point[0] for point in inner]
                ys = [point[1] for point in inner]
                for segment in segments:
                    start = segment["start"]
                    end = segment["end"]
                    if max(start[0], end[0]) < min(xs) or min(start[0], end[0]) > max(xs):
                        continue
                    if max(start[1], end[1]) < min(ys) or min(start[1], end[1]) > max(ys):
                        continue
                    if not _segment_crosses_poly(start, end, inner):
                        continue
                    if _line_hidden_by_later_fill(segment, run, inner, fills):
                        continue
                    key = tuple(round(value, 2) for value in (*start, *end))
                    if key in matched:
                        continue
                    matched.add(key)
                    collisions.append({
                        "page": page_number,
                        "text": run.text[:40],
                        "character": character,
                        "line": [round(value, 2) for value in (*start, *end)],
                        "line_length_pt": round(float(segment["length"]), 2),
                        "stroke_width_pt": round(float(segment["width"]), 2),
                    })
    return collisions


def _rendered_page_metrics(page: pymupdf.Page) -> dict[str, Any]:
    """从最终灰度渲染提取可见内容跨度与画布边缘接触事实。"""
    scale = 0.5
    pix = page.get_pixmap(
        matrix=pymupdf.Matrix(scale, scale),
        colorspace=pymupdf.csGRAY,
        alpha=False,
    )
    width, height = pix.width, pix.height
    samples = pix.samples
    threshold = 245
    min_x, min_y = width, height
    max_x = max_y = -1
    ink_count = 0
    edge_counts = {"top": 0, "right": 0, "bottom": 0, "left": 0}
    for offset, value in enumerate(samples):
        if value >= threshold:
            continue
        y, x = divmod(offset, width)
        ink_count += 1
        min_x = min(min_x, x)
        min_y = min(min_y, y)
        max_x = max(max_x, x)
        max_y = max(max_y, y)
        if y == 0:
            edge_counts["top"] += 1
        if x == width - 1:
            edge_counts["right"] += 1
        if y == height - 1:
            edge_counts["bottom"] += 1
        if x == 0:
            edge_counts["left"] += 1
    if ink_count == 0:
        bbox = None
        width_ratio = height_ratio = 0.0
        margin_ratios = {"left": 1.0, "right": 1.0, "top": 1.0, "bottom": 1.0}
        blank_area_ratio = 1.0
    else:
        bbox = [min_x, min_y, max_x + 1, max_y + 1]
        width_ratio = (max_x + 1 - min_x) / width
        height_ratio = (max_y + 1 - min_y) / height
        margin_ratios = {
            "left": round(min_x / width, 4),
            "right": round((width - (max_x + 1)) / width, 4),
            "top": round(min_y / height, 4),
            "bottom": round((height - (max_y + 1)) / height, 4),
        }
        blank_area_ratio = max(0.0, 1.0 - width_ratio * height_ratio)
    return {
        "render_scale": scale,
        "render_width_px": width,
        "render_height_px": height,
        "ink_pixel_count": ink_count,
        "ink_bbox_px": bbox,
        "content_width_ratio": round(width_ratio, 4),
        "content_height_ratio": round(height_ratio, 4),
        "margin_ratios": margin_ratios,
        "blank_area_ratio": round(blank_area_ratio, 4),
        "edge_ink_pixels": edge_counts,
    }


def _geometry_findings(geometry_path: str | Path | None) -> list[Finding]:
    if geometry_path is None:
        return []

    path = Path(geometry_path)
    if not path.is_file():
        return [Finding(
            "renderer_geometry", 1, "FATAL",
            "renderer did not produce the required panel_geometry.json receipt",
            [{"path": str(path)}],
        )]
    try:
        geometry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [Finding(
            "renderer_geometry", 1, "FATAL",
            f"panel_geometry.json cannot be read: {exc}",
            [{"path": str(path)}],
        )]
    if not isinstance(geometry, dict) or not isinstance(geometry.get("hard_failures"), list):
        return [Finding(
            "renderer_geometry", 1, "FATAL",
            "panel_geometry.json is missing the hard_failures list required by the current renderer contract",
            [{"path": str(path)}],
        )]

    hard: list[Any] = list(geometry["hard_failures"])
    evidence = geometry.get("issue_evidence", [])
    if isinstance(evidence, list):
        hard.extend(item for item in evidence if isinstance(item, dict) and str(item.get("severity", "")).lower() == "hard")
    for key in ("collision_count", "clipping_count"):
        try:
            count = int(geometry.get(key, 0) or 0)
        except (TypeError, ValueError):
            count = 0
        if count > 0:
            hard.append({"type": key, "count": count})

    legend_gap = geometry.get("legend_gap_mm")
    target_gap = geometry.get("legend_gap_range_mm") or geometry.get("legend_gap_target_mm")
    if isinstance(legend_gap, (int, float)) and math.isfinite(float(legend_gap)):
        if not (isinstance(target_gap, list) and len(target_gap) == 2):
            layout = _load_rulebook().get("legend_layout", {})
            target_pt = layout.get("bottom_gap_after_axes_decorations_pt")
            if isinstance(target_pt, list) and len(target_pt) == 2:
                target_gap = [float(target_pt[0]) / PT_PER_MM, float(target_pt[1]) / PT_PER_MM]
        try:
            lower, upper = (float(target_gap[0]), float(target_gap[1]))
            if float(legend_gap) < lower or float(legend_gap) > upper:
                hard.append({"type": "legend_gap_out_of_range", "measured_mm": float(legend_gap),
                             "target_mm": [lower, upper]})
        except (TypeError, ValueError, IndexError):
            hard.append({"type": "invalid_legend_gap_target", "target": target_gap})

    colorbar = geometry.get("colorbar_alignment")
    if isinstance(colorbar, dict):
        for record in colorbar.get("records", []):
            if isinstance(record, dict) and record.get("aligned") is False:
                hard.append({"type": "colorbar_alignment", **record})

    # Older `issues` remain visible as review evidence; they do not override the
    # explicit hard-failure contract or silently turn a soft warning into a block.
    issues = geometry.get("issues", [])
    if not isinstance(issues, list):
        issues = [{"type": "invalid_issues_field", "value": str(issues)}]
    deduplicated: list[Any] = []
    seen: set[str] = set()
    for item in hard:
        key = json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)
        if key not in seen:
            seen.add(key)
            deduplicated.append(item)

    findings = [Finding(
        "renderer_geometry", 1, "FAIL" if deduplicated or geometry.get("ok") is False else "PASS",
        (f"renderer reported {len(deduplicated)} hard geometry failure(s)" if deduplicated
         else "renderer geometry receipt reports a failed layout" if geometry.get("ok") is False
         else "renderer geometry receipt reports no hard failures"),
        [{"path": str(path), "hard_failures": deduplicated[:30]}],
    )]
    if issues:
        findings.append(Finding(
            "renderer_geometry_review", 2, "REVIEW",
            f"renderer supplied {len(issues)} geometry issue(s); inspect the receipt and rendered panel",
            [{"path": str(path), "issues": issues[:30]}],
        ))
    return findings


def lint_pdf(
    pdf_path: str | Path,
    profile: StyleProfile | str | None = None,
    *,
    placed_width_mm: float | None = None,
    placed_height_mm: float | None = None,
    geometry_path: str | Path | None = None,
    renderer_style: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """检查矢量文件及可选 renderer 样式，可按明确放置尺寸复核实际字号。"""
    if profile is None:
        profile = PROFILE_JOURNAL_FINAL
    elif isinstance(profile, str):
        profile = profile_for_name(profile)
    if (placed_width_mm is None) != (placed_height_mm is None):
        raise ValueError("placed_width_mm and placed_height_mm must be provided together")
    if placed_width_mm is not None:
        if not all(math.isfinite(float(value)) and float(value) > 0 for value in (placed_width_mm, placed_height_mm)):
            raise ValueError("placed dimensions must be finite positive millimeters")
    pdf_path = Path(pdf_path)
    findings: list[Finding] = []
    doc = pymupdf.open(pdf_path)
    try:
        pages_meta = []
        for pno, page in enumerate(doc):
            w_mm = page.rect.width / PT_PER_MM
            h_mm = page.rect.height / PT_PER_MM
            pages_meta.append({
                "page": pno,
                "width_pt": round(page.rect.width, 2),
                "height_pt": round(page.rect.height, 2),
                "width_mm": round(w_mm, 2),
                "height_mm": round(h_mm, 2),
            })
        font_scale_by_page: dict[int, float] = {}
        placement_bad_aspect: list[dict[str, Any]] = []
        if placed_width_mm is not None and placed_height_mm is not None:
            for page_meta in pages_meta:
                scale_x = float(placed_width_mm) / page_meta["width_mm"]
                scale_y = float(placed_height_mm) / page_meta["height_mm"]
                font_scale_by_page[int(page_meta["page"])] = min(scale_x, scale_y)
                page_meta["placement"] = {
                    "placed_width_mm": float(placed_width_mm),
                    "placed_height_mm": float(placed_height_mm),
                    "scale_x": round(scale_x, 6),
                    "scale_y": round(scale_y, 6),
                    "font_scale_used": round(min(scale_x, scale_y), 6),
                }
                if not math.isclose(scale_x, scale_y, rel_tol=0.01, abs_tol=1e-6):
                    placement_bad_aspect.append({
                        "page": page_meta["page"],
                        "scale_x": round(scale_x, 6),
                        "scale_y": round(scale_y, 6),
                    })
            findings.append(Finding(
                "placement_aspect_ratio", 1, "FAIL" if placement_bad_aspect else "PASS",
                "placed dimensions distort the source aspect ratio" if placement_bad_aspect
                else "placed dimensions preserve the source aspect ratio",
                placement_bad_aspect,
            ))
        else:
            font_scale_by_page = {int(page["page"]): 1.0 for page in pages_meta}
        runs = extract_runs(doc)
        findings.extend(_geometry_findings(geometry_path))
        if profile.name in {"journal_final", "cell_final", "paper"}:
            bad_strokes = [{"page": pno, "width_pt": drawing["width"]}
                for pno, page in enumerate(doc) for drawing in page.get_drawings()
                if drawing.get("type") in {"s", "fs"} and drawing.get("stroke_opacity", 1) > 0
                and drawing.get("width", 0) > 0
                and not 0.4999 <= drawing["width"] <= 1.5001]
            findings.append(Finding("stroke_width", 1, "FAIL" if bad_strokes else "PASS",
                "Visible strokes must be 0.5–1.5 pt at final size", bad_strokes[:20]))


        # tier1 / 最终渲染事实。一次低分辨率灰度渲染同时服务空白页、内容跨度和
        # 画布边缘接触检查，避免只看 PDF 对象而忽略 viewport / bbox 导出故障。
        rendered_pages = [_rendered_page_metrics(page) for page in doc]
        for page_meta, rendered in zip(pages_meta, rendered_pages):
            page_meta["rendered_visibility"] = rendered
        blank_pages = []
        for pno, rendered in enumerate(rendered_pages):
            if rendered["ink_pixel_count"] == 0:
                blank_pages.append({"page": pno, "page_number": pno + 1})
        findings.append(Finding(
            "no_blank_pages", 1, "FAIL" if blank_pages else "PASS",
            f"发现 {len(blank_pages)} 个全空白页，导出文件不能夹带空白页" if blank_pages
            else "全部页面均包含可见内容",
            blank_pages,
        ))

        # tier1 / 文字层存在 —— 不存在则后续检查全部无意义
        if not runs:
            findings.append(Finding(
                "text_layer_present", 1, "FATAL",
                "矢量文字层为空：字形已被转成轮廓（典型原因是 R 侧用了 showtext）。"
                "本文件无法做任何风格检查，必须改用 cairo_pdf 或 svglite 重新出图。",
            ))
            return _build_report(pdf_path, profile, pages_meta, runs, findings)
        findings.append(Finding(
            "text_layer_present", 1, "PASS",
            f"文字层可读，共 {len(runs)} 个 span",
        ))

        # tier1 / 图内文字必须全英文
        cjk = [
            {"text": r.text, "page": r.page, "chars": CJK_PATTERN.findall(r.text)}
            for r in runs if CJK_PATTERN.search(r.text)
        ]
        findings.append(Finding(
            "no_cjk_in_figure", 1, "FAIL" if cjk else "PASS",
            f"图内出现中日韩字符 {len(cjk)} 处，导出图片中的可见文字必须全为英文" if cjk
            else "图内无中日韩字符",
            cjk[:20],
        ))

        # tier1 / 字号下限与上限
        too_small = [
            {"text": r.text[:40], "size_pt": round(r.size, 2),
             "placed_size_pt": round(r.size * font_scale_by_page.get(r.page, 1.0), 2), "page": r.page}
            for r in runs if r.size * font_scale_by_page.get(r.page, 1.0) < profile.min_font_pt
        ]
        findings.append(Finding(
            "min_font_size", 1, "FAIL" if too_small else "PASS",
            f"{len(too_small)} 处文字小于 {profile.min_font_pt}pt（档位 {profile.name}）" if too_small
            else f"全部文字 >= {profile.min_font_pt}pt",
            too_small[:20],
        ))
        too_big = [
            {"text": r.text[:40], "size_pt": round(r.size, 2),
             "placed_size_pt": round(r.size * font_scale_by_page.get(r.page, 1.0), 2), "page": r.page}
            for r in runs if r.size * font_scale_by_page.get(r.page, 1.0) > profile.max_font_pt
        ]
        findings.append(Finding(
            "max_font_size", 1, "FAIL" if too_big else "PASS",
            f"{len(too_big)} 处文字大于 {profile.max_font_pt}pt，疑似超规格标题" if too_big
            else f"全部文字 <= {profile.max_font_pt}pt",
            too_big[:20],
        ))

        if renderer_style is not None:
            rulebook = _load_rulebook()
            if profile.name not in rulebook:
                raise ValueError(f"Renderer style checks require a named rulebook profile, got {profile.name!r}.")
            policy = rulebook[profile.name]
            role_keys = (
                ("ordinary", "fontsize"),
                ("axis", "axis_fontsize"),
                ("title", "title_fontsize"),
                ("tick", "tick_fontsize"),
                ("legend", "legend_fontsize"),
                ("panel", "panel_fontsize"),
            )
            role_evidence = []
            role_mismatches = []
            renderer_scales = sorted(set(font_scale_by_page.values())) or [1.0]
            for role, key in role_keys:
                lower = float(policy["min_pt"])
                upper = float(policy["max_pt"])
                if profile.name == "presentation":
                    lower = 14.0 if role in {"tick", "legend"} else 16.0
                raw_actual = renderer_style.get(key)
                try:
                    actual = float(raw_actual)
                    placed_values = [actual * scale for scale in renderer_scales]
                    # PDF page dimensions have floating-point serialization error.
                    valid = math.isfinite(actual) and all(lower - 1e-6 <= value <= upper + 1e-6 for value in placed_values)
                except (TypeError, ValueError):
                    actual = None
                    placed_values = []
                    valid = False
                record = {"role": role, "style_key": key, "minimum_pt": lower, "maximum_pt": upper,
                          "default_pt": float(policy[key]), "renderer_source_pt": actual,
                          "placement_scale_by_page": renderer_scales,
                          "renderer_placed_pt_by_page": [round(value, 3) for value in placed_values],
                          "within_profile_role_range": valid}
                role_evidence.append(record)
                if not valid:
                    role_mismatches.append(record)
            profile_aliases = rulebook.get("surface_profiles", {})
            for profile_key in ("lint_profile", "target_surface"):
                requested = renderer_style.get(profile_key)
                if requested is not None and profile_aliases.get(requested, requested) != profile.name:
                    role_mismatches.append({
                        "role": "profile", "style_key": profile_key, "renderer_profile": requested,
                        "lint_profile": profile.name, "within_profile_role_range": False,
                    })
            observed_sizes = sorted({
                round(r.size * font_scale_by_page.get(r.page, 1.0), 1) for r in runs
            })
            findings.append(Finding(
                "renderer_font_roles", 1, "FAIL" if role_mismatches else "PASS",
                "renderer font-role parameters differ from the authoritative profile"
                if role_mismatches else
                "renderer font-role parameters match the authoritative profile; exported spans are checked independently",
                [{"roles": role_evidence, "mismatches": role_mismatches,
                  "pdf_placed_span_sizes_pt": observed_sizes}],
            ))

        # tier1 / 字体必须无衬线且在白名单内
        bad_fonts = sorted({
            r.font for r in runs
            if not any(w in _norm_font(r.font) for w in (("arial",) if profile.name in {"journal_final", "cell_final", "paper"} else SANS_WHITELIST))
        })
        findings.append(Finding(
            "sans_serif_font", 1, "FAIL" if bad_fonts else "PASS",
            f"出现非白名单字体：{bad_fonts}" if bad_fonts
            else f"字体均在无衬线白名单内：{sorted({r.font for r in runs})}",
            [{"font": f} for f in bad_fonts],
        ))

        # tier1 / 严禁图面底部或画布内残留方法、参数、筛选漏斗、截断或后端注释文字（前后端分离硬门禁）
        aligned_for_fn = _aligned_label_spans(runs)
        footnote_re = re.compile(
            r"(?:"
            r"\btarget\s+pool\b"
            r"|\bnot\s+in\s+prior\b"
            r"|\bclipped\s+to\b"
            r"|\bquantiles?\b"
            r"|\branked\s+by\b"
            r"|\bhigh-confidence\s+l\d\b"
            r"|\bl0\s+mapping\b"
            r"|\bbottom\s+n\s+values\b"
            r"|\bindependent\s+scatac\b"
            r"|\bharmony\s+(?:rna\s+)?umap\s+shows\b"
            r"|\bcontact-dependent\b"
            r"|\bsingle-cell\s+wilcoxon\b"
            r"|\bactivity\s+from\s+[\d,]+\s+up\b"
            r"|\bwith\s+prior\s+targets\b"
            r"|\bpeak\s+stage\s+mean\b"
            r"|\bscore\s*(?:>=|≥)\s*0\.\d"
            r"|\b\d+\s+up\s*(?:->|→)"
            r"|\b\d+\s+motifs?\s+ranked\b"
            r"|\b(?:filtered|screened|selected|computed|normalized|scaled|aggregated)\s+(?:by|from|using|with)\b"
            r"|^(?:note|source|method|methods|pipeline|filter|cutoff|threshold)\s*:"
            r")",
            re.I,
        )
        footnote_hits = []
        for r in runs:
            txt = r.text.strip()
            if not txt or id(r) in aligned_for_fn:
                continue
            m = footnote_re.search(txt)
            if m:
                footnote_hits.append({
                    "text": txt[:100],
                    "matched": m.group(0),
                    "size_pt": round(r.size, 2),
                    "page": r.page,
                })
        findings.append(Finding(
            "no_canvas_method_footnote", 1, "FAIL" if footnote_hits else "PASS",
            f"图面出现 {len(footnote_hits)} 处方法/筛选/后端注释文字（须移至图外图注或工作台正文）"
            if footnote_hits else "图面无违规的方法/筛选/后端底部注释文字",
            footnote_hits[:10],
        ))

        # tier1 / 逐 panel 硬门禁：严禁 plot legend / 坐标轴 / 分面出现脚本拼接串、内部缩写、
        # 误差棒/排序/作者年份/样本比例括号或单位冲突（不跳过成组对齐的 legend 条目）
        legend_axis_hits = []
        seen_legend_axis: set[tuple[int, str, str]] = set()
        for r in runs:
            txt_run = r.text.strip()
            for cat, matched in _match_all_nonstandard_canvas_text(txt_run):
                key = (r.page, cat, matched.lower())
                if key not in seen_legend_axis:
                    seen_legend_axis.add(key)
                    legend_axis_hits.append({
                        "category": cat,
                        "text": txt_run[:100],
                        "matched": matched,
                        "size_pt": round(r.size, 2),
                        "page": r.page,
                    })
        for joined_txt, anchor_run in _paired_multiline_runs(runs):
            for cat, matched in _match_all_nonstandard_canvas_text(joined_txt):
                key = (anchor_run.page, cat, matched.lower())
                if key not in seen_legend_axis:
                    seen_legend_axis.add(key)
                    legend_axis_hits.append({
                        "category": cat,
                        "text": joined_txt[:100],
                        "matched": matched,
                        "size_pt": round(anchor_run.size, 2),
                        "page": anchor_run.page,
                    })
        findings.append(Finding(
            "no_nonstandard_plot_legend_or_axis_text", 1, "FAIL" if legend_axis_hits else "PASS",
            f"图内 plot legend / 坐标轴 / 分面出现 {len(legend_axis_hits)} 处非 CNS 规范文字（脚本拼接、内部缩写、误差棒/排序/样本比例或单位冲突）"
            if legend_axis_hits else "图内 plot legend 与坐标轴文案符合 CNS 规范（无脚本拼接、内部缩写或冗余统计定义）",
            legend_axis_hits[:10],
        ))

        # tier1 / 反过度防御单主估计值森林图门禁：同一画布不得同时暴露 raw/unadjusted/crude 与 partial/adjusted 估计量
        dual_candidates: list[dict[str, Any]] = [
            {"text": r.text, "page": r.page, "size_pt": round(r.size, 2)}
            for r in runs if r.text.strip()
        ]
        for joined_txt, anchor_run in _paired_multiline_runs(runs):
            dual_candidates.append({"text": joined_txt, "page": anchor_run.page, "size_pt": round(anchor_run.size, 2)})
        for joined_txt, anchor_run in _paired_sameline_runs(runs):
            dual_candidates.append({"text": joined_txt, "page": anchor_run.page, "size_pt": round(anchor_run.size, 2)})
        raw_est_hits, adj_est_hits = _find_dual_raw_adjusted_hits(dual_candidates)
        dual_blocked = bool(raw_est_hits and adj_est_hits)
        findings.append(Finding(
            "no_defensive_dual_raw_adjusted_forest", 1, "FAIL" if dual_blocked else "PASS",
            "同一画布同时暴露未校正（Raw/Unadjusted/Crude）与校正（Partial/Adjusted）双口径估计量；"
            "森林图每行只展示单一锁定主效应量，未校正基线请移入上游总览图、*_source.tsv（in_plot = FALSE）或图外 Figure Legend"
            if dual_blocked else "未在同一画布叠加未校正与校正双口径估计量",
            (raw_est_hits[:5] + adj_est_hits[:5]) if dual_blocked else [],
        ))

        # tier2 / 长文字提示
        # 副标题与 caption 的权威判定在源码侧（code_no_subtitle / code_no_caption）；
        # 图侧只能提示，因为长文字也可能是合法数据标签，例如 GO term 名称。
        # 这里排除成组对齐的刻度标签，避免把数据标签误判成说明文字。
        aligned = _aligned_label_spans(runs)
        long_lines = [
            {"text": r.text, "chars": len(r.text.strip()), "size_pt": round(r.size, 2), "page": r.page}
            for r in runs
            if len(r.text.strip()) > profile.line_max_chars and id(r) not in aligned
        ]
        findings.append(Finding(
            "long_text_hint", 2, "FAIL" if long_lines else "PASS",
            f"{len(long_lines)} 处未成组的长文字超过 {profile.line_max_chars} 字符，"
            f"可能是 caption 式说明；成组对齐的刻度标签已排除" if long_lines
            else f"无未成组的超长图内文字（成组刻度标签已排除）",
            long_lines[:10],
        ))

        # tier2 / 同排刻度标签净间距
        label_runs = [r for r in runs if _has_label_content(r)]
        crowded = _crowded_label_pairs(label_runs, profile.min_label_gap_pt)
        findings.append(Finding(
            "label_gap", 2, "FAIL" if crowded else "PASS",
            f"{len(crowded)} 对同排同字号标签净间距小于 {profile.min_label_gap_pt}pt，"
            f"即使不重叠也会连成一片不可读" if crowded
            else f"同排标签净间距均不小于 {profile.min_label_gap_pt}pt",
            crowded[:15],
        ))

        # tier2 / 同列上下相邻文字纵向压叠
        rowhits = _row_collisions(label_runs, profile.max_row_overlap_ratio)
        findings.append(Finding(
            "row_collision", 2, "FAIL" if rowhits else "PASS",
            f"{len(rowhits)} 对同列上下文字纵向压叠超过字号的 {profile.max_row_overlap_ratio:.0%}，"
            f"折行标签与相邻标签会读不清归属" if rowhits
            else f"同列上下文字纵向压叠均未超过字号的 {profile.max_row_overlap_ratio:.0%}",
            rowhits[:15],
        ))

        # tier2 / 单条标签是否吃掉绘图区
        page_w = pages_meta[0]["width_pt"] if pages_meta else 0.0
        wide = []
        if page_w > 0:
            for r in runs:
                w = r.bbox[2] - r.bbox[0]
                if w / page_w > profile.max_label_width_ratio:
                    wide.append({"text": r.text[:60], "width_pt": round(w, 1),
                                 "ratio": round(w / page_w, 3), "page": r.page})
        findings.append(Finding(
            "label_width_ratio", 2, "FAIL" if wide else "PASS",
            f"{len(wide)} 条文字宽度超过画布宽度的 {profile.max_label_width_ratio:.0%}，"
            f"绘图区会被标签挤压" if wide
            else f"无文字宽度超过画布宽度的 {profile.max_label_width_ratio:.0%}",
            sorted(wide, key=lambda d: -d["ratio"])[:8],
        ))

        # tier1 / 疑似主标题长度
        max_size = max(r.size for r in runs)
        titles = [r for r in runs if abs(r.size - max_size) < 0.05]
        over = [
            {"text": t.text, "chars": len(t.text.strip()), "size_pt": round(t.size, 2), "page": t.page}
            for t in titles if len(t.text.strip()) > profile.title_max_chars
        ]
        findings.append(Finding(
            "title_concise", 1, "FAIL" if over else "PASS",
            f"最大字号({max_size:.1f}pt)文字中有 {len(over)} 处超过 {profile.title_max_chars} 字符；"
            f"主标题只允许极短的对象或指标名" if over
            else f"最大字号({max_size:.1f}pt)文字均在 {profile.title_max_chars} 字符内",
            over[:10] or [{"text": t.text, "size_pt": round(t.size, 2)} for t in titles[:6]],
        ))

        # tier1 / 严禁“草台班子”汇报陈述式主标题（默认省略主标题；仅多图同轴消歧时留 1–3 词常规字重对象短标）
        page_heights = {p["page"]: float(p["height_pt"]) for p in pages_meta}
        report_title_hits = []
        seen_rt: set[tuple[int, str, str]] = set()
        for t in titles:
            ph = page_heights.get(t.page, 0.0)
            if ph > 0 and t.bbox[1] > ph * 0.35:
                continue
            if abs(t.direction[0]) <= 0.7:
                continue
            t_txt = t.text.strip()
            for cat, matched in _match_report_style_title(t_txt):
                key = (t.page, cat, matched.lower())
                if key not in seen_rt:
                    seen_rt.add(key)
                    report_title_hits.append({
                        "category": cat,
                        "text": t_txt[:100],
                        "matched": matched,
                        "size_pt": round(t.size, 2),
                        "page": t.page,
                    })
        findings.append(Finding(
            "no_report_style_main_title", 1, "FAIL" if report_title_hits else "PASS",
            f"顶部疑似汇报/草台班子主标题（{len(report_title_hits)} 处）；单图轴标/分面自明时默认省略主标题（title = NULL），确需消歧仅留 1–3 词对象短标"
            if report_title_hits else "顶部无汇报陈述式主标题",
            report_title_hits[:10],
        ))

        # tier1 / 画布尺寸与比例
        bad_canvas = [
            p for p in pages_meta
            if not (profile.canvas_min_mm <= p["width_mm"] <= profile.canvas_max_mm)
        ]
        findings.append(Finding(
            "canvas_size", 1, "FAIL" if bad_canvas else "PASS",
            f"{len(bad_canvas)} 页宽度不在 {profile.canvas_min_mm}-{profile.canvas_max_mm}mm 内" if bad_canvas
            else f"画布宽度均在 {profile.canvas_min_mm}-{profile.canvas_max_mm}mm 内",
            bad_canvas,
        ))
        bad_aspect = []
        for page in pages_meta:
            height = float(page["height_pt"])
            ratio = float(page["width_pt"]) / height if height > 0 else float("inf")
            if not (profile.min_canvas_aspect_ratio <= ratio <= profile.max_canvas_aspect_ratio):
                bad_aspect.append({**page, "aspect_ratio": round(ratio, 3)})
        findings.append(Finding(
            "canvas_aspect_ratio", 1, "FAIL" if bad_aspect else "PASS",
            f"{len(bad_aspect)} 页长宽比不在 {profile.min_canvas_aspect_ratio:g}-"
            f"{profile.max_canvas_aspect_ratio:g} 内，疑似异常导出画布" if bad_aspect
            else "画布长宽比均在允许范围内",
            bad_aspect,
        ))

        # tier1 / 最终可见内容不能退化成贴边窄条。一类 viewport 故障的
        # 页面尺寸本身完全合法，只有渲染后的内容跨度能暴露主图已落在画布外。
        narrow_content = []
        for pno, rendered in enumerate(rendered_pages):
            if rendered["ink_pixel_count"] == 0:
                continue
            if (
                rendered["content_width_ratio"] < profile.min_content_span_ratio
                or rendered["content_height_ratio"] < profile.min_content_span_ratio
            ):
                narrow_content.append({
                    "page": pno,
                    "content_width_ratio": rendered["content_width_ratio"],
                    "content_height_ratio": rendered["content_height_ratio"],
                    "ink_bbox_px": rendered["ink_bbox_px"],
                })
        findings.append(Finding(
            "visible_content_span", 1, "FAIL" if narrow_content else "PASS",
            f"{len(narrow_content)} 页最终可见内容在至少一个轴向小于画布的 "
            f"{profile.min_content_span_ratio:.0%}，疑似主图移出 viewport 或异常裁切"
            if narrow_content else "最终可见内容未退化成贴边窄条",
            narrow_content,
        ))

        # tier1 / 严禁四周残留大面积无效白边（保障后期组图与汇报高信息密度）
        excessive_ws = []
        for pno, rendered in enumerate(rendered_pages):
            if rendered["ink_pixel_count"] == 0:
                continue
            m_ratios = rendered.get("margin_ratios") or {}
            over_sides = {k: v for k, v in m_ratios.items() if v > profile.max_single_margin_ratio}
            blank_r = float(rendered.get("blank_area_ratio", 0.0))
            if blank_r > profile.max_blank_area_ratio or over_sides:
                excessive_ws.append({
                    "page": pno,
                    "blank_area_pct": round(blank_r * 100.0, 1),
                    "margins_pct": {k: round(v * 100.0, 1) for k, v in m_ratios.items()},
                    "over_sides": {k: round(v * 100.0, 1) for k, v in over_sides.items()},
                })
        findings.append(Finding(
            "no_excessive_whitespace", 1, "FAIL" if excessive_ws else "PASS",
            f"{len(excessive_ws)} 页四周无效白边超标（空白面积 > {profile.max_blank_area_ratio:.0%} 或单边 > {profile.max_single_margin_ratio:.0%}），"
            "请收紧绘图外边距或运行 python -m plotagent.trim_whitespace <pdf> --sync-png 无损去白边（保留 3-5 pt 呼吸边）"
            if excessive_ws else "四周外边距紧凑，无大面积无效白边",
            excessive_ws,
        ))

        # tier1 / 最终可见墨迹触碰 MediaBox 边界通常意味着 tight bbox 或 viewport
        # 已把字形、导引线或面板裁掉。正常科研图应保留最小外边距。
        edge_contact = []
        for pno, rendered in enumerate(rendered_pages):
            touched = {
                side: count
                for side, count in rendered["edge_ink_pixels"].items()
                if count > 0
            }
            if touched:
                edge_contact.append({"page": pno, "edge_ink_pixels": touched})
        findings.append(Finding(
            "visible_content_within_canvas", 1, "FAIL" if edge_contact else "PASS",
            f"{len(edge_contact)} 页存在最终可见墨迹触碰画布边界，可能被裁切"
            if edge_contact else "最终可见内容与画布边界均有留白",
            edge_contact,
        ))

        # tier1 / 文字重叠（有向矩形，避免旋转标签误报）。超过 25% 的真实字框
        # 相交已经直接破坏可读性，不再只交给后续视觉审查兜底。
        overlaps = []
        by_page: dict[int, list[TextRun]] = {}
        for r in label_runs:
            by_page.setdefault(r.page, []).append(r)
        for pno, group in by_page.items():
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    ratio = overlap_ratio(group[i].quad, group[j].quad)
                    if ratio > profile.overlap_ratio_threshold:
                        overlaps.append({
                            "page": pno,
                            "ratio": round(ratio, 3),
                            "a": group[i].text[:30],
                            "b": group[j].text[:30],
                        })
        overlaps.sort(key=lambda d: -d["ratio"])
        findings.append(Finding(
            "text_overlap", 1, "FAIL" if overlaps else "PASS",
            f"{len(overlaps)} 对文字相交超过 {profile.overlap_ratio_threshold:.0%}（按有向矩形计算）" if overlaps
            else f"无文字相交超过 {profile.overlap_ratio_threshold:.0%}（按有向矩形计算）",
            overlaps[:15],
        ))

        # tier1 / 直线描边穿过字形内部。旧门禁只比较文字框之间的相交，
        # 因而会漏掉网格线、参考线或数据线从标签字形中穿过的情况。
        # 这里按非空白字符逐字恢复有向框，并收缩到内部后才判相交，以减少
        # 仅擦过字体外框留白、轴刻度或图例键的误报。
        line_collisions = _text_line_collisions(doc, label_runs)
        findings.append(Finding(
            "text_vector_line_collision", 1, "FAIL" if line_collisions else "PASS",
            f"{len(line_collisions)} 条直线描边穿过非空白字形内部；网格线、参考线和数据线不得穿字"
            if line_collisions else "无直线描边穿过非空白字形内部",
            line_collisions[:30],
        ))

        # tier1 / 文字是否越界或贴边。仅检查“已经越出”会漏掉字形框恰好被
        # MediaBox 截断的情况，因此要求最小可见安全边距。
        clipped = []
        for pno, page in enumerate(doc):
            rect = page.rect
            for r in by_page.get(pno, []):
                x0, y0, x1, y1 = r.bbox
                clearance = profile.canvas_edge_clearance_pt
                if (
                    x0 < rect.x0 + clearance
                    or y0 < rect.y0 + clearance
                    or x1 > rect.x1 - clearance
                    or y1 > rect.y1 - clearance
                ):
                    clipped.append({"page": pno, "text": r.text[:30],
                                    "bbox": [round(v, 1) for v in r.bbox],
                                    "required_clearance_pt": clearance})
        findings.append(Finding(
            "text_within_canvas", 1, "FAIL" if clipped else "PASS",
            f"{len(clipped)} 处文字越界或距画布边界不足 "
            f"{profile.canvas_edge_clearance_pt:g}pt，存在裁切风险" if clipped
            else f"文字均在画布内且至少保留 {profile.canvas_edge_clearance_pt:g}pt 边距",
            clipped[:15],
        ))

        report = _build_report(pdf_path, profile, pages_meta, runs, findings)
        if renderer_style is not None:
            report["renderer_style_evidence"] = {
                key: renderer_style.get(key) for key in (
                    "lint_profile", "target_surface", "fontsize", "axis_fontsize", "title_fontsize",
                    "tick_fontsize", "legend_fontsize", "panel_fontsize",
                )
            }
        return report
    finally:
        doc.close()


def _mask_source_literals(text: str) -> tuple[str, list[dict[str, Any]]]:
    """Mask strings/comments without changing offsets, retaining literal evidence separately."""
    masked = list(text)
    literals: list[dict[str, Any]] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "#":
            end = text.find("\n", index)
            if end < 0:
                end = len(text)
            for offset in range(index, end):
                masked[offset] = " "
            index = end
            continue
        if char not in {"'", '"', "`"}:
            index += 1
            continue
        quote = char
        triple = text[index:index + 3] == quote * 3
        delimiter = quote * (3 if triple else 1)
        end = index + len(delimiter)
        while end < len(text):
            if text[end] == "\\":
                end += 2
                continue
            if text.startswith(delimiter, end):
                break
            end += 1
        literal_end = min(len(text), end + len(delimiter))
        content_start = index + len(delimiter)
        content_end = end if end < len(text) else len(text)
        content = text[content_start:content_end]
        marker = "E" if content == "" else "S"
        for offset in range(index, literal_end):
            if text[offset] != "\n":
                masked[offset] = " "
        masked[index] = marker
        literals.append({
            "start": index,
            "end": literal_end,
            "value": content,
            "line": text.count("\n", 0, index) + 1,
        })
        index = literal_end
    return "".join(masked), literals


def _argument_expression(source: str, start: int) -> str:
    depth = 0
    for index in range(start, len(source)):
        char = source[index]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            if depth == 0:
                return source[start:index].strip()
            depth -= 1
        elif char == "," and depth == 0:
            return source[start:index].strip()
    return source[start:].strip()


def _line_location(text: str, offset: int) -> dict[str, Any]:
    line_number = text.count("\n", 0, offset) + 1
    lines = text.splitlines()
    code = lines[line_number - 1].strip()[:160] if line_number <= len(lines) else ""
    return {"line": line_number, "code": code}


def _source_call_ranges(source: str, pattern: re.Pattern[str]) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    for match in pattern.finditer(source):
        opening = source.find("(", match.start(), match.end())
        if opening < 0:
            continue
        depth = 1
        for index in range(opening + 1, len(source)):
            if source[index] == "(":
                depth += 1
            elif source[index] == ")":
                depth -= 1
                if depth == 0:
                    ranges.append((match.start(), index + 1))
                    break
    return ranges


def _source_literal_values(literals: Sequence[dict[str, Any]], start: int, end: int) -> list[dict[str, Any]]:
    return [literal for literal in literals if start <= literal["start"] < end]


def lint_source(source_path: str | Path) -> dict[str, Any]:
    """Check source-level rules while keeping ordinary scientific labels intact."""
    source_path = Path(source_path)
    text = source_path.read_text(encoding="utf-8", errors="replace")
    code, literals = _mask_source_literals(text)
    lines = text.splitlines()
    code_lines = code.splitlines()
    findings: list[Finding] = []

    hits_by_rule: dict[str, list[dict[str, Any]]] = {}
    for pattern, rule, desc in CODE_FORBIDDEN:
        for lno, line in enumerate(code_lines, 1):
            if pattern.search(line):
                hits_by_rule.setdefault(rule, []).append({"line": lno, "code": line.strip()[:120]})

    for literal in literals:
        prefix = code[max(0, literal["start"] - 100):literal["start"]]
        if literal["value"].strip().lower() == "showtext" and re.search(r"\b(?:library|require)\s*\(\s*$", prefix):
            hits_by_rule.setdefault("code_no_showtext", []).append(_line_location(text, literal["start"]))

    for _, rule, desc in CODE_FORBIDDEN:
        if rule in {f.rule for f in findings}:
            continue
        hits = hits_by_rule.get(rule, [])
        fatal = rule == "code_no_showtext"
        findings.append(Finding(
            rule, 1,
            ("FATAL" if fatal else "FAIL") if hits else "PASS",
            f"{desc}（{len(hits)} 处）" if hits else f"未出现：{desc.split('；')[0]}",
            hits[:10],
        ))

    # R subtitle/caption fields are parsed across lines; only blank values are allowed.
    for field_name, rule, desc in (
        ("subtitle", "code_no_subtitle", "源码设置 subtitle；图内不放副标题"),
        ("caption", "code_no_caption", "源码设置 caption；图注留在图外"),
    ):
        hits = []
        for match in re.finditer(rf"\b{field_name}\s*=\s*", code, re.I):
            expression = re.sub(r"\s+", "", _argument_expression(code, match.end()))
            if expression not in {"E", "NULL", "None", "element_blank()"}:
                hits.append(_line_location(text, match.start()))
        findings.append(Finding(
            rule, 1, "FAIL" if hits else "PASS",
            f"{desc}（{len(hits)} 处）" if hits else f"未出现可见的 {field_name} 文本",
            hits[:10],
        ))

    # 逐 panel 源码侧硬门禁：仅检查可见绘图标签/plot legend/坐标轴调用中的字符串字面量，
    # 不误伤数据框列名（如 avg_log2FC）或代码注释。
    visible_label_calls = re.compile(
        r"\b(?:labs|xlab|ylab|ggtitle|annotate|guide_legend|guide_colorbar|guide_colourbar|"
        r"scale_(?:color|colour|fill|size|shape|linetype|alpha|x|y)_[A-Za-z0-9_]+|"
        r"Legend|Heatmap|set_xlabel|set_ylabel|set_title|suptitle|xlabel|ylabel|title|legend|colorbar|set_label)\s*\(",
        re.I,
    )
    visible_kw_prefix = re.compile(
        r"(?:\b(?:title|label|labels|xlab|ylab|x|y|name|color|colour|fill|size|shape|linetype|legend_labels|headers?|col_labels|column_labels|est_lbl)\s*(?:=|<-)\s*(?:c\s*\([^)]*)?)$",
        re.I,
    )
    bad_label_hits = []
    seen_src_label: set[tuple[int, str]] = set()
    candidate_literals: list[dict[str, Any]] = []
    seen_lit_offsets: set[int] = set()
    for start, end in _source_call_ranges(code, visible_label_calls):
        for lit in _source_literal_values(literals, start, end):
            if lit["start"] not in seen_lit_offsets:
                seen_lit_offsets.add(lit["start"])
                candidate_literals.append(lit)
    for lit in literals:
        if lit["start"] in seen_lit_offsets:
            continue
        prefix = code[max(0, lit["start"] - 90):lit["start"]]
        if visible_kw_prefix.search(prefix):
            seen_lit_offsets.add(lit["start"])
            candidate_literals.append(lit)
    for lit in candidate_literals:
        for cat, matched in _match_all_nonstandard_canvas_text(lit["value"]):
            loc = _line_location(text, lit["start"])
            key = (loc["line"], cat, matched.lower())
            if key not in seen_src_label:
                seen_src_label.add(key)
                bad_label_hits.append({
                    **loc,
                    "category": cat,
                    "matched": matched,
                    "literal": lit["value"][:100],
                })
    findings.append(Finding(
        "code_no_nonstandard_plot_legend_or_axis_text", 1, "FAIL" if bad_label_hits else "PASS",
        f"绘图源码的 plot legend / 坐标轴 / 标题出现 {len(bad_label_hits)} 处非 CNS 规范文案"
        if bad_label_hits else "绘图源码的 plot legend 与坐标轴标签符合 CNS 规范",
        bad_label_hits[:10],
    ))

    # 源码侧单主估计值反过度防御森林图门禁：仅检查可见标签/表头/图例字面量，不误伤列名（如 rho_unadjusted）或图注说明
    src_dual_candidates = [
        {
            "text": re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), lit["value"]),
            **_line_location(text, lit["start"]),
        }
        for lit in candidate_literals
    ]
    src_raw_hits, src_adj_hits = _find_dual_raw_adjusted_hits(src_dual_candidates)
    src_dual_blocked = bool(src_raw_hits and src_adj_hits)
    findings.append(Finding(
        "code_no_defensive_dual_raw_adjusted_forest", 1, "FAIL" if src_dual_blocked else "PASS",
        "绘图源码同时暴露未校正（Raw/Unadjusted/Crude）与校正（Partial/Adjusted）可见表头/图例；"
        "请只保留单一锁定主估计值，未校正基线留存源表或图外 Figure Legend"
        if src_dual_blocked else "绘图源码未同时暴露未校正与校正双口径表头/图例",
        (src_raw_hits[:5] + src_adj_hits[:5]) if src_dual_blocked else [],
    ))

    # 源码侧主标题专项硬门禁：仅检查显式主标题参数/调用（ggtitle / set_title / suptitle / plt.title / labs(title=...) / ax.set(title=...)），
    # 不检查 guide_legend(title=...) / scale_*(name=...) 等图例标题。
    main_title_calls = re.compile(r"\b(?:ggtitle|set_title|suptitle|plt\.title)\s*\(", re.I)
    main_title_kw_calls = re.compile(r"\b(?:labs|ax\.set)\s*\(", re.I)
    title_lits: list[dict[str, Any]] = []
    seen_tl: set[int] = set()
    for start, end in _source_call_ranges(code, main_title_calls):
        for lit in _source_literal_values(literals, start, end):
            if lit["start"] not in seen_tl:
                prefix = code[max(start, lit["start"] - 40):lit["start"]]
                if re.search(r"(?:fontweight|weight|loc|family|color|colour|ha|va|fontname)\s*=\s*$", prefix, re.I):
                    continue
                seen_tl.add(lit["start"])
                title_lits.append(lit)
    for start, end in _source_call_ranges(code, main_title_kw_calls):
        for lit in _source_literal_values(literals, start, end):
            if lit["start"] not in seen_tl:
                prefix = code[max(start, lit["start"] - 30):lit["start"]]
                if re.search(r"\btitle\s*=\s*$", prefix, re.I):
                    seen_tl.add(lit["start"])
                    title_lits.append(lit)
    bad_title_hits = []
    seen_bt: set[tuple[int, str, str]] = set()
    for lit in title_lits:
        for cat, matched in _match_report_style_title(lit["value"]):
            loc = _line_location(text, lit["start"])
            key = (loc["line"], cat, matched.lower())
            if key not in seen_bt:
                seen_bt.add(key)
                bad_title_hits.append({
                    **loc,
                    "category": cat,
                    "matched": matched,
                    "literal": lit["value"][:100],
                })
    findings.append(Finding(
        "code_no_report_style_main_title", 1, "FAIL" if bad_title_hits else "PASS",
        f"绘图源码主标题出现 {len(bad_title_hits)} 处汇报/草台班子句式（默认应 title = NULL；仅同轴消歧时留 1–3 词常规字重对象短标）"
        if bad_title_hits else "绘图源码无汇报陈述式主标题",
        bad_title_hits[:10],
    ))

    # matplotlib 必须嵌入 TrueType，否则文字层不可靠；字符串值已单独保留。
    if re.search(r"\bmatplotlib\b|\bpyplot\b", code, re.I):
        ok = re.search(r"pdf\.fonttype\s*\]?\s*[=:]\s*42", code, re.I)
        if not ok:
            ok = any(
                literal["value"].strip().lower() == "pdf.fonttype"
                and re.search(r"\]\s*=\s*42\b", code[literal["end"]:code.find("\n", literal["end"]) if "\n" in code[literal["end"]:] else len(code)])
                for literal in literals
            )
        findings.append(Finding(
            "code_pdf_fonttype42", 1, "PASS" if ok else "FAIL",
            "已设置 pdf.fonttype = 42" if ok
            else "使用了 matplotlib 但未设置 pdf.fonttype = 42，"
                 "默认 Type 3 会让文字层不可靠，门禁可能失效",
        ))

    heuristic_hits: dict[str, list[dict[str, Any]]] = {}
    heuristic_messages: dict[str, str] = {}
    for pattern, rule, desc in SOURCE_HEURISTICS:
        heuristic_messages[rule] = desc
        for lno, line in enumerate(code_lines, 1):
            if pattern.search(line):
                heuristic_hits.setdefault(rule, []).append({
                    "line": lno,
                    "code": lines[lno - 1].strip()[:160] if lno <= len(lines) else "",
                })

    for literal in literals:
        value = literal["value"].strip().lower()
        prefix = code[max(0, literal["start"] - 180):literal["start"]]
        if value in {"jet", "rainbow"} and re.search(r"(?:cmap|colormap|cmap_name)\s*=\s*$|get_cmap\s*\(\s*$|set_cmap\s*\(\s*$", prefix, re.I):
            heuristic_hits.setdefault("code_no_jet_rainbow", []).append(_line_location(text, literal["start"]))
        if value == "bold":
            if re.search(r"(?:axes\.(?:labelweight|titleweight)|font\.weight)\s*=?\s*['\"]?\s*$", prefix, re.I):
                heuristic_hits.setdefault("code_no_mechanical_bold", []).append(_line_location(text, literal["start"]))
            elif re.search(r"(?:axis\.text(?:\.[xy])?|axis\.title(?:\.[xy])?|plot\.title|legend\.(?:text|title)|(?<![\w.])text)\s*=\s*element_text\([^)]*face\s*=\s*$", prefix, re.I):
                heuristic_hits.setdefault("code_no_mechanical_bold", []).append(_line_location(text, literal["start"]))
            elif re.search(r"\b(?:set_title|suptitle|plt\.title)\s*\([^;\n)]*(?:fontweight|weight)\s*=\s*$", prefix, re.I):
                heuristic_hits.setdefault("code_no_mechanical_bold", []).append(_line_location(text, literal["start"]))
            else:
                same_line = [item["value"].strip().lower() for item in literals if item["line"] == literal["line"]]
                if any(item in {"axes.labelweight", "axes.titleweight", "font.weight"} for item in same_line):
                    heuristic_hits.setdefault("code_no_mechanical_bold", []).append(_line_location(text, literal["start"]))
    for rule, desc in heuristic_messages.items():
        hits = heuristic_hits.get(rule, [])
        findings.append(Finding(
            rule, 2,
            "FAIL" if hits else "PASS",
            f"{desc}（{len(hits)} 处）" if hits else f"未出现：{desc}",
            hits[:10],
        ))

    # Only flag evidence-bearing figure-level prose/provenance; p-values, units,
    # and ordinary axis annotations stay untouched for human interpretation.
    figure_text_calls = re.compile(r"\b(?:figtext|(?:plt|fig|figure)\s*\.\s*text|plot_annotation)\s*\(", re.I)
    footer_cues = re.compile(
        r"\b(?:generated\s+(?:by|at)|rendered\s+(?:by|at)|run[_ ]?id|task[_ ]?id|attempt[_ ]?id|"
        r"sha[-_ ]?256|debug(?:ging)?|output\s+(?:path|directory)|created\s+at|elapsed[_ ]?ms|"
        r"abbreviations?:|note:|each\s+dot\s+represents|data\s+were\s+(?:normalized|filtered|processed))\b",
        re.I,
    )
    footer_hits = []
    for start, end in _source_call_ranges(code, figure_text_calls):
        for literal in _source_literal_values(literals, start, end):
            if footer_cues.search(literal["value"]):
                footer_hits.append({**_line_location(text, literal["start"]), "evidence": footer_cues.search(literal["value"]).group(0)})
    findings.append(Finding(
        "code_figure_footer_review", 2, "REVIEW" if footer_hits else "PASS",
        "Figure-level prose or internal provenance needs real-output review" if footer_hits
        else "No evidence-bearing figure footer/caption or internal provenance found",
        footer_hits[:10],
    ))

    # Pair QC evidence with the actual custom-shape call. A separate QC variable
    # elsewhere in the source must not turn an ordinary volcano threshold into a
    # QC overlay warning.
    qc_pattern = re.compile(r"\b(?:qc[_ ]?(?:threshold|cutoff|pass|fail|region|flag)|quality[_ ]control)\b", re.I)
    shape_calls = re.compile(
        r"\b(?:axhline|axvline|axhspan|axvspan|geom_hline|geom_vline|geom_rect|"
        r"Line2D|Patch|Rectangle|Polygon|PathPatch|add_patch|add_artist|fill_between)\s*\(",
        re.I,
    )
    qc_hits = []
    seen_qc_evidence: set[int] = set()
    for start, end in _source_call_ranges(code, shape_calls):
        call_code = code[start:end]
        call_literals = _source_literal_values(literals, start, end)
        qc_evidence = qc_pattern.search(call_code)
        qc_label = next((item for item in call_literals
                         if re.search(r"\bqc\b|quality\s+control", item["value"], re.I)), None)
        if qc_evidence or qc_label:
            evidence_offset = start + qc_evidence.start() if qc_evidence else qc_label["start"]
            if evidence_offset not in seen_qc_evidence:
                seen_qc_evidence.add(evidence_offset)
                qc_hits.append({**_line_location(text, evidence_offset),
                                "evidence": "QC-specific source plus custom shape/legend construction"})
    findings.append(Finding(
        "code_custom_qc_overlay_review", 2, "REVIEW" if qc_hits else "PASS",
        "A QC-specific overlay or legend needs evidence and real-output review" if qc_hits
        else "No QC-specific custom threshold shape/legend evidence found",
        qc_hits,
    ))

    # Flag scripts that supply explicit subset data= to both geom_violin() and geom_boxplot(),
    # while allowing standard geom_violin() + inner geom_boxplot(width = ...) IQR overlays.
    violin_subset_calls = [
        (start, end)
        for start, end in _source_call_ranges(code, re.compile(r"\bgeom_violin\s*\(", re.I))
        if re.search(r"\bdata\s*=", code[start:end], re.I)
    ]
    boxplot_subset_calls = [
        (start, end)
        for start, end in _source_call_ranges(code, re.compile(r"\bgeom_boxplot\s*\(", re.I))
        if re.search(r"\bdata\s*=", code[start:end], re.I)
    ]
    mixed_vb_hits = []
    if violin_subset_calls and boxplot_subset_calls:
        for start, _ in violin_subset_calls[:3] + boxplot_subset_calls[:3]:
            mixed_vb_hits.append({
                **_line_location(text, start),
                "evidence": "geom_violin(data = ...) and geom_boxplot(data = ...) both present in one script",
            })
    findings.append(Finding(
        "code_no_mixed_subset_violin_boxplot", 2, "REVIEW" if mixed_vb_hits else "PASS",
        "同一脚本对不同子集分别使用 geom_violin(data = ...) 与 geom_boxplot(data = ...)；"
        "请确认同层级并排对比是否应统一为一致分布图型（标准 geom_violin() + 内嵌 geom_boxplot(width = ...) 不受影响）"
        if mixed_vb_hits else "未在同一脚本检测到混用子集级 geom_violin 与 geom_boxplot",
        mixed_vb_hits,
    ))

    return {
        "target": str(source_path),
        "kind": "source",
        "findings": [asdict(f) for f in findings],
        "summary": _summarize(findings),
    }


def _build_report(path: Path, profile: StyleProfile, pages_meta, runs, findings) -> dict[str, Any]:
    sizes = sorted({round(r.size, 1) for r in runs})
    return {
        "target": str(path),
        "kind": "figure",
        "profile": profile.name,
        "pages": pages_meta,
        "text_stats": {
            "span_count": len(runs),
            "font_sizes_pt": sizes,
            "fonts": sorted({r.font for r in runs}),
            "rotated_span_count": sum(
                1 for r in runs if abs(r.direction[0] - 1.0) > 1e-6 or abs(r.direction[1]) > 1e-6
            ),
            "placed_font_sizes_pt": sorted({
                round(r.size * float(pages_meta[r.page].get("placement", {}).get("font_scale_used", 1.0)), 1)
                for r in runs
            }),
        },
        "findings": [asdict(f) for f in findings],
        "summary": _summarize(findings),
    }


def _summarize(findings: Iterable[Finding]) -> dict[str, Any]:
    fs = list(findings)
    t1_fail = [f.rule for f in fs if f.tier == 1 and f.status in {"FAIL", "FATAL"}]
    t2_fail = [f.rule for f in fs if f.tier == 2 and f.status == "FAIL"]
    t2_review = [f.rule for f in fs if f.tier == 2 and f.status == "REVIEW"]
    fatal = [f.rule for f in fs if f.status == "FATAL"]
    return {
        "tier1_pass": not t1_fail,
        "tier1_failed_rules": t1_fail,
        "tier2_failed_rules": t2_fail,
        "tier2_review_rules": t2_review,
        "fatal_rules": fatal,
        # REVIEW 是明确的人眼复核路由；tier2 不会改变自动硬门禁。
        "gate": "BLOCK" if t1_fail else "ALLOW",
    }


def main(argv: Sequence[str]) -> int:
    if not argv:
        print("用法: figure_lint.py [--profile paper|presentation] <文件...>", file=sys.stderr)
        return 2
    args = list(argv)
    profile = PROFILE_JOURNAL_FINAL
    if args[0] == "--profile":
        profile = profile_for_name(args[1])
        args = args[2:]

    reports = []
    for target in args:
        p = Path(target)
        if p.suffix.lower() == ".pdf":
            reports.append(lint_pdf(p, profile))
        else:
            reports.append(lint_source(p))
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return 0 if all(r["summary"]["gate"] == "ALLOW" for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
