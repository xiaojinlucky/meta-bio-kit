"""风格门禁负向验证。

只会输出 PASS 的门禁等于没有门禁，因此每条规则都必须有一个必然违规的样本证明它会拦。
重叠检测尤其关键：修掉旋转文字误报之后，必须同时证明真实重叠仍然抓得到，
否则等于把这条规则悄悄关掉了。
"""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf
import pytest

from plotagent.figure_lint import (
    StyleProfile,
    PROFILE_JOURNAL_FINAL,
    PROFILE_PRESENTATION,
    lint_pdf,
    lint_source,
    profile_for_name,
)
from plotagent.paths import package_data

P = StyleProfile(name="geometry_test", min_font_pt=12, max_font_pt=20, title_max_chars=40, line_max_chars=48, canvas_min_mm=80, canvas_max_mm=300)


def status_of(report: dict, rule: str) -> str:
    for f in report["findings"]:
        if f["rule"] == rule:
            return f["status"]
    return "MISSING"


def make_pdf(tmp_path: Path, name: str, draw, width: float = 400, height: float = 300) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=width, height=height)
    draw(page)
    out = tmp_path / name
    doc.save(out)
    doc.close()
    return out


def write_src(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


# ---------------------------------------------------------------- 图侧反例

def test_cjk_in_figure_blocked(tmp_path):
    def draw(page):
        page.insert_text((50, 100), "Expression level", fontsize=12, fontname="helv")
        page.insert_text((50, 150), "细胞类型", fontsize=12, fontname="china-s")

    r = lint_pdf(make_pdf(tmp_path, "cjk.pdf", draw), P)
    assert status_of(r, "no_cjk_in_figure") == "FAIL"
    assert r["summary"]["gate"] == "BLOCK"


def test_font_too_small_blocked_and_profile_dependent(tmp_path):
    def draw(page):
        page.insert_text((50, 100), "Gene A", fontsize=6.5, fontname="helv")
        page.insert_text((50, 150), "Gene B", fontsize=12, fontname="helv")

    pdf = make_pdf(tmp_path, "tiny.pdf", draw)
    assert status_of(lint_pdf(pdf, P), "min_font_size") == "FAIL"
    # 最小字号从随包 rulebook 读取；7pt 是当前 paper profile 的下限。
    assert PROFILE_JOURNAL_FINAL.min_font_pt == 7
    assert status_of(lint_pdf(pdf, PROFILE_JOURNAL_FINAL), "min_font_size") == "FAIL"


def test_paper_accepts_seven_eight_and_nondefault_ten_eleven_pt_spans(tmp_path):
    def draw(page):
        for index, size in enumerate((7, 8, 10, 11)):
            page.insert_text((40, 45 + index * 40), f"Font {size}", fontsize=size, fontname="helv")

    report = lint_pdf(make_pdf(tmp_path, "paper_font_range.pdf", draw), PROFILE_JOURNAL_FINAL)
    assert status_of(report, "min_font_size") == "PASS"
    assert status_of(report, "max_font_size") == "PASS"
    assert report["text_stats"]["font_sizes_pt"] == [7.0, 8.0, 10.0, 11.0]


def test_paper_and_presentation_profiles_follow_rulebook():
    assert PROFILE_JOURNAL_FINAL.min_font_pt == 7
    assert PROFILE_JOURNAL_FINAL.max_font_pt == 12
    assert PROFILE_PRESENTATION is not None
    assert PROFILE_PRESENTATION.min_font_pt == 14
    assert PROFILE_PRESENTATION.max_font_pt == 20
    assert profile_for_name("paper") is profile_for_name("cell_final")
    assert profile_for_name("cell_final") is profile_for_name("journal_final")
    assert profile_for_name("presentation") is PROFILE_PRESENTATION


def test_presentation_font_limits_are_enforced_from_profile(tmp_path):
    def draw(page):
        page.insert_text((40, 60), "Below minimum", fontsize=13, fontname="helv")
        page.insert_text((40, 100), "Above maximum", fontsize=21, fontname="helv")

    report = lint_pdf(make_pdf(tmp_path, "presentation_sizes.pdf", draw), PROFILE_PRESENTATION)
    assert status_of(report, "min_font_size") == "FAIL"
    assert status_of(report, "max_font_size") == "FAIL"


@pytest.mark.parametrize("profile_name", ["paper", "presentation"])
def test_renderer_font_roles_use_rulebook_and_pdf_span_evidence(tmp_path, profile_name):
    rulebook = json.loads(package_data("visual_rulebook.json").read_text(encoding="utf-8"))
    canonical = rulebook["presentation" if profile_name == "presentation" else "journal_final"]

    def draw(page):
        page.insert_text((40, 60), "Axis", fontsize=canonical["axis_fontsize"], fontname="helv")
        page.insert_text((40, 100), "Tick", fontsize=canonical["tick_fontsize"], fontname="helv")

    pdf = make_pdf(tmp_path, f"{profile_name}_roles.pdf", draw)
    renderer_style = {
        "lint_profile": profile_name,
        **{key: canonical[key] for key in (
            "fontsize", "axis_fontsize", "title_fontsize", "tick_fontsize", "legend_fontsize", "panel_fontsize",
        )},
    }
    good = lint_pdf(pdf, profile_name, renderer_style=renderer_style)
    role_finding = next(f for f in good["findings"] if f["rule"] == "renderer_font_roles")
    assert role_finding["status"] == "PASS"
    observed = role_finding["locations"][0]["pdf_placed_span_sizes_pt"]
    assert canonical["axis_fontsize"] in observed
    assert canonical["tick_fontsize"] in observed

    renderer_style["tick_fontsize"] = (
        13 if profile_name == "presentation" else 6
    )
    mismatched = lint_pdf(pdf, profile_name, renderer_style=renderer_style)
    assert status_of(mismatched, "renderer_font_roles") == "FAIL"
    if profile_name == "presentation":
        renderer_style["tick_fontsize"] = 15
        assert status_of(lint_pdf(pdf, profile_name, renderer_style=renderer_style), "renderer_font_roles") == "PASS"
        renderer_style["axis_fontsize"] = 15
        assert status_of(lint_pdf(pdf, profile_name, renderer_style=renderer_style), "renderer_font_roles") == "FAIL"


def test_explicit_placement_checks_effective_font_size(tmp_path):
    def draw(page):
        page.insert_text((50, 100), "Visible label", fontsize=16, fontname="helv")

    pdf = make_pdf(tmp_path, "placed.pdf", draw)
    width_mm = 400 / (72 / 25.4)
    height_mm = 300 / (72 / 25.4)
    report = lint_pdf(
        pdf,
        PROFILE_JOURNAL_FINAL,
        placed_width_mm=width_mm / 2,
        placed_height_mm=height_mm / 2,
        renderer_style={
            "lint_profile": "paper",
            "fontsize": 16,
            "axis_fontsize": 16,
            "title_fontsize": 16,
            "tick_fontsize": 16,
            "legend_fontsize": 16,
            "panel_fontsize": 16,
        },
    )
    assert status_of(report, "placement_aspect_ratio") == "PASS"
    assert status_of(report, "min_font_size") == "PASS"
    assert status_of(report, "renderer_font_roles") == "PASS"
    assert report["text_stats"]["placed_font_sizes_pt"] == [8.0]
    below_profile_minimum = lint_pdf(
        pdf,
        PROFILE_JOURNAL_FINAL,
        placed_width_mm=width_mm * 0.4,
        placed_height_mm=height_mm * 0.4,
    )
    assert status_of(below_profile_minimum, "min_font_size") == "FAIL"


def test_placement_dimensions_must_be_explicitly_paired(tmp_path):
    def draw(page):
        page.insert_text((40, 60), "Label", fontsize=16, fontname="helv")

    pdf = make_pdf(tmp_path, "placement.pdf", draw)
    with pytest.raises(ValueError, match="provided together"):
        lint_pdf(pdf, placed_width_mm=85)


def test_geometry_hard_failures_block_but_legacy_issues_route_for_review(tmp_path):
    def draw(page):
        page.draw_rect((10, 10, 390, 290), width=1)
        page.insert_text((28, 45), "Label", fontsize=12, fontname="helv")

    pdf = make_pdf(tmp_path, "geometry.pdf", draw)
    receipt = tmp_path / "panel_geometry.json"
    receipt.write_text(json.dumps({
        "schema_version": "plotagent.panel_geometry.v2",
        "ok": False,
        "hard_failures": ["legend_panel_collision"],
        "issue_evidence": [{"type": "legend_panel_collision", "severity": "hard", "evidence": {"overlap_mm2": 1}}],
        "issues": ["legend overlaps the data panel"],
        "collision_count": 1,
        "clipping_count": 0,
    }), encoding="utf-8")
    blocked = lint_pdf(pdf, P, geometry_path=receipt)
    assert status_of(blocked, "renderer_geometry") == "FAIL"
    assert "renderer_geometry" in blocked["summary"]["tier1_failed_rules"]

    receipt.write_text(json.dumps({
        "schema_version": "plotagent.panel_geometry.v2",
        "ok": True,
        "hard_failures": [],
        "issue_evidence": [],
        "issues": ["non-blocking geometry note"],
        "collision_count": 0,
        "clipping_count": 0,
    }), encoding="utf-8")
    review = lint_pdf(pdf, P, geometry_path=receipt)
    assert status_of(review, "renderer_geometry") == "PASS"
    assert status_of(review, "renderer_geometry_review") == "REVIEW"
    assert review["summary"]["gate"] == "ALLOW"
    assert "renderer_geometry_review" in review["summary"]["tier2_review_rules"]


def test_blank_page_in_multipage_pdf_blocked(tmp_path):
    doc = pymupdf.open()
    doc.new_page(width=400, height=300)
    page = doc.new_page(width=400, height=300)
    page.insert_text((50, 100), "Survival probability", fontsize=12, fontname="helv")
    pdf = tmp_path / "blank_first_page.pdf"
    doc.save(pdf)
    doc.close()

    r = lint_pdf(pdf, P)
    assert status_of(r, "no_blank_pages") == "FAIL"
    assert r["summary"]["gate"] == "BLOCK"


def test_lone_long_text_hinted(tmp_path):
    """孤立长文字给出提示；权威的 caption/subtitle 判定在源码侧。"""
    long_text = ("Differential expression between groups was assessed by "
                 "Wilcoxon rank-sum test, n = 6 per group, p < 0.001")

    def draw(page):
        page.insert_text((20, 120), long_text, fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "caption.pdf", draw, width=600), P)
    assert status_of(r, "long_text_hint") == "FAIL"
    # 该样本同时是全图最大字号的孤立长文字，因此 title_concise 也会命中并阻断。
    # 这是预期行为：孤立的最大字号长文字本身就该按标题拦。
    assert status_of(r, "title_concise") == "FAIL"
    assert "long_text_hint" not in r["summary"]["tier1_failed_rules"]


def test_aligned_long_data_labels_not_hinted(tmp_path):
    """成组对齐的长数据标签（如 GO term 名称）不得被当成说明性文字。

    真实富集图上 GO term 名长达 82 字符，属合法坐标轴标签。
    """
    terms = [
        "positive regulation of nervous system development",
        "leukocyte migration involved in inflammatory response",
        "regulation of protein modification by small protein conjugation",
        "regulation of epithelial cell proliferation involved in development",
    ]

    def draw(page):
        # 右边缘对齐，模拟 y 轴刻度标签
        for i, t in enumerate(terms):
            w = pymupdf.get_text_length(t, fontname="helv", fontsize=12)
            page.insert_text((560 - w, 80 + i * 40), t, fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "go_labels.pdf", draw, width=600, height=300), P)
    assert status_of(r, "long_text_hint") == "PASS", r["findings"]


def test_crowded_same_row_labels_detected(tmp_path):
    """同排标签净间距过小要能抓到。

    用两种字体保证它们保持为两个独立 span：PyMuPDF 会把同字体、同基线的相邻文字
    合并成单个 span，所以"完全贴合的刻度标签"这一形态在文字层里根本不以两个 span
    出现，本规则覆盖的是仍然分属两个 span 的情况（真实场景如 ggrepel 自动避让失败）。
    """
    def draw(page):
        page.insert_text((100, 250), "Tmem132c", fontsize=12, fontname="helv")
        # 略高 1pt、水平方向仍与前者重叠，模拟 ggrepel 避让失败
        page.insert_text((150, 249), "GeneX", fontsize=12, fontname="hebo")

    pdf = make_pdf(tmp_path, "crowded.pdf", draw)
    r = lint_pdf(pdf, P)
    assert r["text_stats"]["span_count"] == 2, "前提是两个独立 span"
    assert status_of(r, "label_gap") == "FAIL", r["findings"]


def test_span_merge_limitation_is_documented(tmp_path):
    """记录已知边界：完全贴合的同字体刻度标签会被合并成一个 span。

    这条不是能力断言，而是防止后来者以为 label_gap 能覆盖该形态。
    """
    def draw(page):
        x = 100.0
        for t in ["25", "50", "75"]:
            page.insert_text((x, 250), t, fontsize=12, fontname="helv")
            x += pymupdf.get_text_length(t, fontname="helv", fontsize=12) + 0.3

    r = lint_pdf(make_pdf(tmp_path, "merged.pdf", draw), P)
    assert r["text_stats"]["span_count"] == 1
    assert status_of(r, "label_gap") == "PASS"


def test_normal_tick_spacing_not_flagged(tmp_path):
    def draw(page):
        for i, t in enumerate(["25", "50", "75"]):
            page.insert_text((100 + i * 60, 250), t, fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "spaced.pdf", draw), P)
    assert status_of(r, "label_gap") == "PASS", r["findings"]


def test_row_collision_detected(tmp_path):
    """同列上下两块文字真的压在一起要抓到。

    实测阈值依据：12pt 折行标签的正常行距约 -0.43pt，而不同标签碰撞时达 -2.4pt。
    """
    def draw(page):
        page.insert_text((60, 150), "vesicle-mediated transport", fontsize=12, fontname="helv")
        # 基线只差 3pt，两块文字纵向压叠约 -10pt，远超字号 15%
        page.insert_text((60, 153), "regulation of synapse", fontsize=12, fontname="hebo")

    r = lint_pdf(make_pdf(tmp_path, "rowcol.pdf", draw), P)
    assert status_of(r, "row_collision") == "FAIL", r["findings"]


def test_normal_line_spacing_not_flagged(tmp_path):
    """正常折行行距不得误报，否则每张折行标签的图都会被拦。"""
    def draw(page):
        for i, t in enumerate(["cellular response to", "carbohydrate stimulus",
                               "signal release from synapse", "neurotransmitter secretion"]):
            page.insert_text((60, 100 + i * 17), t, fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "lines.pdf", draw, height=400), P)
    assert status_of(r, "row_collision") == "PASS", r["findings"]


def test_overwide_label_flagged(tmp_path):
    def draw(page):
        page.insert_text((10, 150),
                         "regulation of epithelial cell proliferation involved in "
                         "prostate gland development and morphogenesis",
                         fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "wide.pdf", draw, width=400), P)
    assert status_of(r, "label_width_ratio") == "FAIL", r["findings"]


def test_horizontal_overlap_detected(tmp_path):
    def draw(page):
        page.insert_text((60, 120), "CD8+GZMK+", fontsize=12, fontname="helv")
        page.insert_text((62, 121), "CD8+CXCL13+", fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "ovl_h.pdf", draw), P)
    assert status_of(r, "text_overlap") == "FAIL"
    assert "text_overlap" in r["summary"]["tier1_failed_rules"]
    assert r["summary"]["gate"] == "BLOCK"


def test_grid_line_through_glyph_is_blocked(tmp_path):
    """网格线穿过字形必须成为硬门禁，不能只检查文字之间的重叠。"""
    def draw(page):
        page.draw_line((104, 90), (104, 180), color=(0.8, 0.8, 0.8), width=0.6)
        page.insert_text((100, 150), "Observed", fontsize=14, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "text_grid_collision.pdf", draw), P)
    assert status_of(r, "text_vector_line_collision") == "FAIL", r["findings"]
    assert "text_vector_line_collision" in r["summary"]["tier1_failed_rules"]
    assert r["summary"]["gate"] == "BLOCK"


def test_grid_line_hidden_by_opaque_label_box_is_not_reported(tmp_path):
    """底层网格被后绘制的白底完整遮住时，最终像素里并没有穿字。"""
    def draw(page):
        page.draw_line((104, 90), (104, 180), color=(0.8, 0.8, 0.8), width=0.6)
        page.draw_rect(pymupdf.Rect(96, 132, 170, 158), color=None, fill=(1, 1, 1))
        page.insert_text((100, 150), "Observed", fontsize=14, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "occluded_grid.pdf", draw), P)
    assert status_of(r, "text_vector_line_collision") == "PASS", r["findings"]


def test_line_drawn_over_label_box_remains_visible_and_blocked(tmp_path):
    """白底先画、线后画时线仍然可见，不能因存在填充对象而放行。"""
    def draw(page):
        page.draw_rect(pymupdf.Rect(96, 132, 170, 158), color=None, fill=(1, 1, 1))
        page.draw_line((104, 90), (104, 180), color=(0.8, 0.8, 0.8), width=0.6)
        page.insert_text((100, 150), "Observed", fontsize=14, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "visible_grid.pdf", draw), P)
    assert status_of(r, "text_vector_line_collision") == "FAIL", r["findings"]


def test_line_in_interword_space_is_not_reported(tmp_path):
    """直线只经过单词间空白时不应因 span 外框过宽而误报。"""
    def draw(page):
        fontsize = 14
        prefix = pymupdf.get_text_length("Grid", fontname="helv", fontsize=fontsize)
        space = pymupdf.get_text_length(" ", fontname="helv", fontsize=fontsize)
        x = 100 + prefix + space / 2
        page.draw_line((x, 90), (x, 180), color=(0.8, 0.8, 0.8), width=0.6)
        page.insert_text((100, 150), "Grid gap", fontsize=fontsize, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "line_in_space.pdf", draw), P)
    assert status_of(r, "text_vector_line_collision") == "PASS", r["findings"]


def test_line_with_clear_label_gap_is_not_reported(tmp_path):
    def draw(page):
        page.draw_line((80, 90), (80, 180), color=(0.8, 0.8, 0.8), width=0.6)
        page.insert_text((100, 150), "Observed", fontsize=14, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "line_with_gap.pdf", draw), P)
    assert status_of(r, "text_vector_line_collision") == "PASS", r["findings"]


def test_rotated_overlap_still_detected(tmp_path):
    """防止"修误报"退化成"关规则"。"""
    def draw(page):
        page.insert_text((150, 200), "CD8+GZMK+", fontsize=12, fontname="helv", rotate=90)
        page.insert_text((152, 201), "CD8+CXCL13+", fontsize=12, fontname="helv", rotate=90)

    r = lint_pdf(make_pdf(tmp_path, "ovl_rot.pdf", draw), P)
    assert status_of(r, "text_overlap") == "FAIL"


def test_rotated_adjacent_labels_not_false_positive(tmp_path):
    """旋转但不重叠的相邻标签：轴对齐 bbox 会在这里误报。"""
    def draw(page):
        for i, name in enumerate(["CD8+GZMK+", "CD8+CXCL13+", "CD4+FOXP3+", "MKI67"]):
            page.insert_text((80 + i * 45, 320), name, fontsize=12, fontname="helv", rotate=90)

    r = lint_pdf(make_pdf(tmp_path, "rot_ok.pdf", draw, width=500, height=400), P)
    assert status_of(r, "text_overlap") == "PASS"


def test_missing_text_layer_is_fatal(tmp_path):
    def draw(page):
        page.draw_rect(pymupdf.Rect(50, 50, 350, 250), color=(0, 0, 0), fill=(0.8, 0.8, 0.9))

    r = lint_pdf(make_pdf(tmp_path, "no_text.pdf", draw), P)
    assert status_of(r, "text_layer_present") == "FATAL"
    assert r["summary"]["gate"] == "BLOCK"
    assert "text_layer_present" in r["summary"]["fatal_rules"]


def test_serif_font_blocked(tmp_path):
    def draw(page):
        page.insert_text((50, 100), "Expression", fontsize=12, fontname="tiro")

    r = lint_pdf(make_pdf(tmp_path, "serif.pdf", draw), P)
    assert status_of(r, "sans_serif_font") == "FAIL"


def test_verbose_title_blocked(tmp_path):
    def draw(page):
        page.insert_text((20, 60),
                         "Macrophage fraction is higher in treated versus control samples",
                         fontsize=16, fontname="helv")
        page.insert_text((20, 120), "Fraction", fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "title.pdf", draw, width=600), P)
    assert status_of(r, "title_concise") == "FAIL"


def test_clean_figure_allowed(tmp_path):
    def draw(page):
        page.draw_rect((12, 12, 508, 388), color=(0.2, 0.2, 0.2), width=1)
        page.insert_text((40, 60), "Macrophage fraction", fontsize=14, fontname="helv")
        for i, lab in enumerate(["Ctrl", "Treat", "Wash"]):
            page.insert_text((60 + i * 90, 340), lab, fontsize=12, fontname="helv")
        page.insert_text((32, 200), "Fraction", fontsize=12, fontname="helv", rotate=90)

    r = lint_pdf(make_pdf(tmp_path, "clean.pdf", draw, width=520, height=400), P)
    assert r["summary"]["gate"] == "ALLOW", r["summary"]
    assert r["text_stats"]["rotated_span_count"] == 1


def test_narrow_visible_strip_is_blocked_as_viewport_failure(tmp_path):
    """合法页面尺寸不能掩盖主图几乎完全移出 viewport 的灾难性故障。"""
    def draw(page):
        page.draw_rect(pymupdf.Rect(340, 20, 355, 280), color=None, fill=(0.2, 0.5, 0.8))
        page.insert_text((342, 60), "A", fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "narrow_strip.pdf", draw), P)
    assert status_of(r, "visible_content_span") == "FAIL", r["findings"]
    assert r["summary"]["gate"] == "BLOCK"


def test_abnormal_canvas_aspect_ratio_is_blocked(tmp_path):
    def draw(page):
        page.insert_text((40, 60), "Signal", fontsize=12, fontname="helv")
        page.draw_line((20, 100), (700, 100), color=(0.2, 0.2, 0.2), width=1)

    r = lint_pdf(make_pdf(tmp_path, "ribbon.pdf", draw, width=800, height=120), P)
    assert status_of(r, "canvas_aspect_ratio") == "FAIL", r["findings"]


def test_text_touching_canvas_edge_is_hard_blocked(tmp_path):
    def draw(page):
        page.insert_text((0.2, 60), "Clipped label", fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "edge_text.pdf", draw), P)
    assert status_of(r, "text_within_canvas") == "FAIL", r["findings"]
    assert "text_within_canvas" in r["summary"]["tier1_failed_rules"]


def test_visible_ink_touching_canvas_edge_is_blocked(tmp_path):
    def draw(page):
        page.insert_text((40, 60), "Guide", fontsize=12, fontname="helv")
        page.draw_line((0, 100), (160, 100), color=(0.2, 0.2, 0.2), width=2)

    r = lint_pdf(make_pdf(tmp_path, "edge_guide.pdf", draw), P)
    assert status_of(r, "visible_content_within_canvas") == "FAIL", r["findings"]


def test_report_exposes_measurable_facts(tmp_path):
    """纯文本 Agent 靠这份报告代替读图，因此字号/尺寸等事实必须出现在报告里。"""
    def draw(page):
        page.insert_text((40, 60), "Fraction", fontsize=14, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "facts.pdf", draw, width=520, height=400), P)
    assert r["text_stats"]["font_sizes_pt"] == [14.0]
    assert r["pages"][0]["width_mm"] == pytest.approx(183.4, abs=0.5)
    assert r["profile"] == "geometry_test"


# ---------------------------------------------------------------- 源码侧反例

def test_source_subtitle_blocked(tmp_path):
    r = lint_source(write_src(tmp_path, "s.R",
                              'p + labs(title = "X", subtitle = "n = 6 per group")\n'))
    assert status_of(r, "code_no_subtitle") == "FAIL"
    assert r["summary"]["gate"] == "BLOCK"


def test_source_showtext_is_fatal(tmp_path):
    """showtext 会把字形转成轮廓，文字层消失，整套门禁失效，必须致命阻断。"""
    r = lint_source(write_src(tmp_path, "s.R",
                              'library(showtext)\nshowtext_auto()\nggsave("a.pdf")\n'))
    assert status_of(r, "code_no_showtext") == "FATAL"
    assert r["summary"]["gate"] == "BLOCK"


def test_source_caption_blocked(tmp_path):
    r = lint_source(write_src(tmp_path, "s.R", 'p + labs(caption = "Wilcoxon test")\n'))
    assert status_of(r, "code_no_caption") == "FAIL"


def test_source_explicitly_cleared_subtitle_and_caption_allowed(tmp_path):
    r = lint_source(write_src(
        tmp_path,
        "s.R",
        "p + theme(plot.subtitle = element_blank(), plot.caption = element_blank())\n"
        "p + labs(subtitle = NULL, caption = NULL)\n"
        "p + labs(subtitle = '', caption = \"\")\n",
    ))
    assert status_of(r, "code_no_subtitle") == "PASS"
    assert status_of(r, "code_no_caption") == "PASS"


def test_source_empty_prefix_cannot_hide_visible_subtitle_or_caption(tmp_path):
    r = lint_source(write_src(
        tmp_path,
        "s.R",
        'p + labs(subtitle = "" |> paste0("Visible subtitle"))\n'
        'p + labs(caption = "" |> paste0("Visible caption"))\n',
    ))
    assert status_of(r, "code_no_subtitle") == "FAIL"
    assert status_of(r, "code_no_caption") == "FAIL"


def test_matplotlib_requires_fonttype42(tmp_path):
    bad = lint_source(write_src(tmp_path, "b.py",
                                "import matplotlib.pyplot as plt\nplt.savefig('a.pdf')\n"))
    assert status_of(bad, "code_pdf_fonttype42") == "FAIL"

    good = lint_source(write_src(tmp_path, "g.py",
                                 "import matplotlib as mpl\n"
                                 "mpl.rcParams['pdf.fonttype'] = 42\n"
                                 "import matplotlib.pyplot as plt\nplt.savefig('a.pdf')\n"))
    assert status_of(good, "code_pdf_fonttype42") == "PASS"


def test_commented_violation_not_flagged(tmp_path):
    r = lint_source(write_src(tmp_path, "s.R",
                              '# 不要写 subtitle = "..."\np + labs(title = "X")\n'))
    assert status_of(r, "code_no_subtitle") == "PASS"


def test_clean_source_allowed(tmp_path):
    r = lint_source(write_src(tmp_path, "s.R",
                              'p <- ggplot(d, aes(x, y)) + geom_point()\n'
                              'ggsave("a.pdf", device = cairo_pdf)\n'))
    assert r["summary"]["gate"] == "ALLOW", r["summary"]


def test_source_jet_rainbow_and_mechanical_bold_are_tier2(tmp_path):
    dirty = lint_source(write_src(
        tmp_path,
        "bad.py",
        "import matplotlib.pyplot as plt\n"
        "plt.rcParams['axes.labelweight'] = 'bold'\n"
        "plt.imshow(matrix, cmap='rainbow')\n"
        "mpl.rcParams['pdf.fonttype'] = 42\n",
    ))
    assert status_of(dirty, "code_no_jet_rainbow") == "FAIL"
    assert status_of(dirty, "code_no_mechanical_bold") == "FAIL"
    assert dirty["summary"]["gate"] == "ALLOW"

    clean = lint_source(write_src(
        tmp_path,
        "ok.py",
        "import matplotlib as mpl\n"
        "mpl.rcParams['pdf.fonttype'] = 42\n"
        "ax.scatter(x, y, cmap='YlGn')\n"
        "ax.text(0.02, 0.98, 'A', fontweight='bold')\n",
    ))
    assert status_of(clean, "code_no_jet_rainbow") == "PASS"
    assert status_of(clean, "code_no_mechanical_bold") == "PASS"


def test_long_label_text_does_not_trigger_caption_regex(tmp_path):
    label = ("This long GO term mentions caption = in its biological wording " * 3).strip()
    source = f'''\
# subtitle = "commented example"
labels = ["{label}"]
ax.set_ylabel("Concentration (mg/mL)")
'''
    report = lint_source(write_src(tmp_path, "long_label.py", source))
    assert status_of(report, "code_no_caption") == "PASS", report["findings"]
    assert status_of(report, "code_no_subtitle") == "PASS", report["findings"]


def test_multiline_caption_is_still_blocked_and_multiline_blank_is_allowed(tmp_path):
    visible = lint_source(write_src(
        tmp_path,
        "visible_caption.R",
        'p + labs(\n  caption = "Wilcoxon test, P = 0.03"\n)\n',
    ))
    assert status_of(visible, "code_no_caption") == "FAIL"

    cleared = lint_source(write_src(
        tmp_path,
        "blank_caption.R",
        'p + labs(\n  caption = NULL,\n  subtitle = element_blank()\n)\n',
    ))
    assert status_of(cleared, "code_no_caption") == "PASS"
    assert status_of(cleared, "code_no_subtitle") == "PASS"


def test_figure_footer_review_uses_specific_provenance_evidence(tmp_path):
    legal = lint_source(write_src(
        tmp_path,
        "pvalue.py",
        'fig.text(0.5, 0.02, "P = 0.03, concentration (mg/mL)")\n',
    ))
    assert status_of(legal, "code_figure_footer_review") == "PASS"

    internal = lint_source(write_src(
        tmp_path,
        "footer.py",
        'fig.text(0.5, 0.02, "Generated by PlotAgent, run_id=abc123")\n',
    ))
    assert status_of(internal, "code_figure_footer_review") == "REVIEW"
    assert "code_figure_footer_review" in internal["summary"]["tier2_review_rules"]
    assert internal["summary"]["gate"] == "ALLOW"


def test_custom_qc_shape_is_reviewed_without_flagging_volcano_or_group_shapes(tmp_path):
    qc = lint_source(write_src(
        tmp_path,
        "qc_overlay.py",
        'ax.axvline(qc_threshold, label="QC threshold")\nax.legend()\n',
    ))
    assert status_of(qc, "code_custom_qc_overlay_review") == "REVIEW"

    qc_patch = lint_source(write_src(
        tmp_path,
        "qc_patch.py",
        'ax.add_patch(Rectangle((0, 0), 1, 1, label="QC region"))\n',
    ))
    assert status_of(qc_patch, "code_custom_qc_overlay_review") == "REVIEW"

    ordinary = lint_source(write_src(
        tmp_path,
        "ordinary_threshold.py",
        'ax.axvline(log2fc_threshold, label="Treatment")\n'
        'ax.scatter(x, y, label="Control")\nax.legend()\n',
    ))
    assert status_of(ordinary, "code_custom_qc_overlay_review") == "PASS"

    unrelated_qc_variable = lint_source(write_src(
        tmp_path,
        "unrelated_qc_and_volcano.py",
        'qc_threshold = estimate_qc_threshold(data)\n'
        'ax.axvline(log2fc_threshold, label="Treatment")\n',
    ))
    assert status_of(unrelated_qc_variable, "code_custom_qc_overlay_review") == "PASS"


def test_symbol_only_censor_marks_are_not_treated_as_labels(tmp_path):
    """KM 删失标记是数据字形，不得触发标签间距或文字碰撞规则。"""
    def draw(page):
        page.insert_text((40, 50), "Time", fontsize=12, fontname="helv")
        page.insert_text((80, 100), "||| ||||||", fontsize=12, fontname="helv")
        page.insert_text((82, 101), "||", fontsize=12, fontname="helv")
        page.insert_text((83, 92), "|", fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "censor_marks.pdf", draw), P)
    assert status_of(r, "label_gap") == "PASS", r["findings"]
    assert status_of(r, "row_collision") == "PASS", r["findings"]
    assert status_of(r, "text_overlap") == "PASS", r["findings"]


def test_overlapping_significance_symbols_are_still_labels(tmp_path):
    """只排除 KM 的竖线删失标记，显著性星号仍必须参加重叠检查。"""
    def draw(page):
        page.insert_text((40, 50), "P value", fontsize=12, fontname="helv")
        page.insert_text((80, 100), "***", fontsize=12, fontname="helv")
        page.insert_text((82, 101), "***", fontsize=12, fontname="helv")

    r = lint_pdf(make_pdf(tmp_path, "significance_marks.pdf", draw), P)
    assert status_of(r, "text_overlap") == "FAIL", r["findings"]


# ---------------------------------------------------------------- 真实历史成品

REAL_DIR = Path("runs")


def test_legacy_catastrophic_canvas_regression_is_blocked():
    """真实历史反例：页面尺寸合法也不能放过主热图只剩右侧窄条。"""
    pdf = Path("legacy_catastrophic_canvas.pdf")
    if not pdf.is_file():
        pytest.skip("OPTIONAL_DEPENDENCY_EXPECTED: historical anti-example is not shipped in this tree")
    r = lint_pdf(pdf, P)
    assert status_of(r, "visible_content_span") == "FAIL", r["findings"]
    assert "visible_content_span" in r["summary"]["tier1_failed_rules"]


@pytest.mark.parametrize("name", ["dotplot_final.pdf", "heatmap_final.pdf", "composition_final.pdf"])
def test_real_outputs_no_false_overlap(name):
    """已由人工真图审查通过的历史成品不得被门禁误报重叠。"""
    matches = sorted(REAL_DIR.glob(f"*/**/{name}")) if REAL_DIR.exists() else []
    if not matches:
        pytest.skip(f"OPTIONAL_DEPENDENCY_EXPECTED: historical PDF {name} is not shipped in this tree")
    r = lint_pdf(matches[-1], P)
    assert status_of(r, "text_overlap") == "PASS", r["findings"]


def test_no_canvas_method_footnote_blocks_backend_prose(tmp_path):
    pdf = tmp_path / "footnote_bad.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=400, height=300)
    page.insert_text((120, 25), "Stromal signaling", fontsize=10, fontname="helv")
    page.insert_text((30, 280), "Target pool: Top 200 up DEGs (Not in prior: Actb)", fontsize=8, fontname="helv")
    doc.save(pdf)
    doc.close()
    report = lint_pdf(pdf)
    rule_map = {f["rule"]: f for f in report["findings"]}
    assert rule_map["no_canvas_method_footnote"]["tier"] == 1
    assert rule_map["no_canvas_method_footnote"]["status"] == "FAIL"
    assert report["summary"]["gate"] == "BLOCK"


def test_nonstandard_plot_legend_and_axis_text_blocked_in_pdf(tmp_path):
    """Tier-1 硬门禁必须拦截 PDF 中的脚本拼接 plot legend、内部缩写、误差棒/排序/样本比例与单位冲突。"""
    pdf = tmp_path / "bad_legend.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=300)
    page.insert_text((30, 35), "Factor 1 (Stage2 peak)", fontsize=10, fontname="helv")
    page.insert_text((30, 80), "Factor loading (mean +/- SE)", fontsize=9, fontname="helv")
    page.insert_text((30, 110), "Stage2 tissue source", fontsize=9, fontname="helv")
    page.insert_text((30, 130), "KO + Day3 expr + regulon", fontsize=9, fontname="helv")
    page.insert_text((30, 150), "Positive (3/3)", fontsize=9, fontname="helv")
    page.insert_text((30, 175), "Fraction of cells (%)", fontsize=9, fontname="helv")
    page.insert_text((30, 200), "Mean", fontsize=9, fontname="helv")
    page.insert_text((30, 211), "logCP10K", fontsize=9, fontname="helv")
    page.insert_text((30, 240), "Subtypes ordered by score in Thiel 2025", fontsize=9, fontname="helv")
    doc.save(pdf)
    doc.close()

    report = lint_pdf(pdf)
    rule_map = {f["rule"]: f for f in report["findings"]}
    f = rule_map["no_nonstandard_plot_legend_or_axis_text"]
    assert f["tier"] == 1
    assert f["status"] == "FAIL"
    cats = {item["category"] for item in f["locations"]}
    assert "script_concat_legend_or_filter" in cats
    assert "internal_stage_or_pipeline_shorthand" in cats
    assert "fraction_percent_unit_conflict" in cats
    assert "errorbar_or_ci_on_axis_or_legend" in cats
    assert "sorting_instruction_on_canvas" in cats
    assert "author_year_on_canvas" in cats
    assert "sample_ratio_parentheses" in cats
    assert "ascii_log2fc_or_spoiler_bracket" in cats
    assert report["summary"]["gate"] == "BLOCK"


def test_clean_cns_plot_legend_and_bio_plus_symbols_pass_pdf(tmp_path):
    """标准 CNS 图内文案与合法生物符号（CD4+ T cells、EPCAM+ cells、ln(CP10K + 1)、log2 fold change）不得误报。"""
    pdf = tmp_path / "good_legend.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=300)
    page.insert_text((30, 40), "Average expression", fontsize=9, fontname="helv")
    page.insert_text((30, 65), "Percent expressed", fontsize=9, fontname="helv")
    page.insert_text((30, 90), "Proportion (%)", fontsize=9, fontname="helv")
    page.insert_text((30, 115), "GeneActivity (Z-score)", fontsize=9, fontname="helv")
    page.insert_text((30, 140), "CD4+ T cells | EPCAM+ cells | CD8+ GZMK+", fontsize=9, fontname="helv")
    page.insert_text((30, 165), "H&E + stroma | ln(CP10K + 1)", fontsize=9, fontname="helv")
    page.insert_text((30, 190), "log2 fold change (Treat versus Ctrl)", fontsize=9, fontname="helv")
    page.insert_text((30, 215), "Positive (q < 0.05) | NS | Negative (q < 0.05)", fontsize=9, fontname="helv")
    doc.save(pdf)
    doc.close()

    report = lint_pdf(pdf)
    assert status_of(report, "no_nonstandard_plot_legend_or_axis_text") == "PASS", report["findings"]


def test_nonstandard_plot_legend_and_axis_text_in_source(tmp_path):
    """源码侧硬门禁只拦截可见标签/图例字面量，不误伤列名 avg_log2FC 或标准 CNS 标签。"""
    bad_r = write_src(
        tmp_path,
        "bad_labels.R",
        'p <- ggplot(df, aes(avg_log2FC, pct)) +\n'
        '  labs(y = "Factor loading (mean +/- SE)", color = "Stage2 tissue source") +\n'
        '  scale_color_manual(labels = c("KO + Day3 expr + regulon", "Positive (3/3)"))\n',
    )
    bad_report = lint_source(bad_r)
    assert status_of(bad_report, "code_no_nonstandard_plot_legend_or_axis_text") == "FAIL"
    assert bad_report["summary"]["gate"] == "BLOCK"

    good_r = write_src(
        tmp_path,
        "good_labels.R",
        'p <- ggplot(df, aes(avg_log2FC, pct)) +\n'
        '  labs(y = "Proportion (%)", color = "Cell type") +\n'
        '  scale_color_manual(labels = c("EPCAM+ cells", "CD4+ T cells", "Other cells"))\n',
    )
    good_report = lint_source(good_r)
    assert status_of(good_report, "code_no_nonstandard_plot_legend_or_axis_text") == "PASS", good_report["findings"]
    assert good_report["summary"]["gate"] == "ALLOW"


def test_raw_database_id_backend_column_and_software_axis_blocked(tmp_path):
    pdf = tmp_path / "raw_db_bad.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=300)
    page.insert_text((30, 60), "HALLMARK_EPITHELIAL_MESENCHYMAL_TRANSITION", fontsize=9, fontname="helv")
    page.insert_text((30, 90), "avg_log2FC", fontsize=9, fontname="helv")
    page.insert_text((30, 120), "CellChat signaling", fontsize=9, fontname="helv")
    doc.save(pdf)
    doc.close()

    report = lint_pdf(pdf)
    rule_map = {f["rule"]: f for f in report["findings"]}
    f = rule_map["no_nonstandard_plot_legend_or_axis_text"]
    assert f["status"] == "FAIL"
    cats = {item["category"] for item in f["locations"]}
    assert "raw_database_pathway_id" in cats
    assert "backend_snake_case_field" in cats
    assert "software_or_pipeline_label_on_canvas" in cats

    good_pdf = tmp_path / "raw_db_good.pdf"
    doc2 = pymupdf.open()
    p2 = doc2.new_page(width=420, height=300)
    p2.insert_text((30, 60), "Epithelial-mesenchymal transition", fontsize=9, fontname="helv")
    p2.insert_text((30, 90), "UMAP_1 | c01_Bn_TCL1A | Signaling pathway", fontsize=9, fontname="helv")
    doc2.save(good_pdf)
    doc2.close()
    assert status_of(lint_pdf(good_pdf), "no_nonstandard_plot_legend_or_axis_text") == "PASS"


def test_report_style_main_title_blocked_in_pdf_and_source(tmp_path):
    bad_pdf = tmp_path / "bad_title.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=300)
    page.insert_text((40, 28), "Comparison of CAF proportions across groups", fontsize=12, fontname="helv")
    page.insert_text((40, 120), "Proportion (%)", fontsize=9, fontname="helv")
    doc.save(bad_pdf)
    doc.close()
    rep_bad = lint_pdf(bad_pdf)
    assert status_of(rep_bad, "no_report_style_main_title") == "FAIL"
    assert rep_bad["summary"]["gate"] == "BLOCK"

    good_pdf = tmp_path / "good_title.pdf"
    doc2 = pymupdf.open()
    p2 = doc2.new_page(width=420, height=300)
    p2.insert_text((160, 28), "CD8+ T cells", fontsize=11, fontname="helv")
    p2.insert_text((40, 120), "Proportion (%)", fontsize=9, fontname="helv")
    doc2.save(good_pdf)
    doc2.close()
    assert status_of(lint_pdf(good_pdf), "no_report_style_main_title") == "PASS"

    bad_r = write_src(
        tmp_path,
        "bad_title.R",
        'p + labs(title = "Top 10 enriched pathways in Epi01")\n'
        'p + ggtitle("Fib01 vs Fib02 (n = 7)")\n',
    )
    rep_r = lint_source(bad_r)
    assert status_of(rep_r, "code_no_report_style_main_title") == "FAIL"
    assert rep_r["summary"]["gate"] == "BLOCK"

    good_py = write_src(
        tmp_path,
        "good_title.py",
        "import matplotlib as mpl\nmpl.rcParams['pdf.fonttype'] = 42\n"
        "ax.set_title('TCGA-BRCA', loc='center')\n",
    )
    rep_py = lint_source(good_py)
    assert status_of(rep_py, "code_no_report_style_main_title") == "PASS"
    assert rep_py["summary"]["gate"] == "ALLOW"


def test_set_title_bold_flagged_as_mechanical_bold(tmp_path):
    src = write_src(
        tmp_path,
        "bold_title.py",
        "import matplotlib as mpl\nmpl.rcParams['pdf.fonttype'] = 42\n"
        "ax.set_title('Tumors', fontweight='bold')\n",
    )
    rep = lint_source(src)
    assert status_of(rep, "code_no_mechanical_bold") == "FAIL"
    assert rep["summary"]["gate"] == "ALLOW"


def _insert_unicode_text(page: pymupdf.Page, point: tuple[float, float], text: str, fontsize: float = 9) -> None:
    """Insert text using a Unicode TTF (Arial/DejaVuSans) when available so Greek glyphs like ρ survive PDF extraction."""
    if any(ord(ch) > 127 for ch in text):
        import shutil
        import subprocess

        candidates: list[Path] = [
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
            Path("/usr/share/fonts/truetype/msttcorefonts/Arial.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
            Path("/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
        ]
        fc = shutil.which("fc-match")
        if fc:
            for family in ("Arial", "Liberation Sans", "DejaVu Sans"):
                try:
                    out = subprocess.check_output([fc, "-f", "%{file}", family], text=True, stderr=subprocess.DEVNULL).strip()
                    if out:
                        candidates.insert(0, Path(out))
                except Exception:
                    pass
        for candidate in candidates:
            if candidate.is_file():
                page.insert_text(point, text, fontsize=fontsize, fontname="ArialUni", fontfile=str(candidate))
                return
    page.insert_text(point, text, fontsize=fontsize, fontname="helv")


@pytest.mark.parametrize("raw_lbl,adj_lbl", [
    ("Raw ρ", "Partial ρ"),
    ("Raw rho", "Partial rho"),
    ("Raw r", "Partial r"),
    ("Unadjusted OR", "Adjusted OR"),
    ("Unadjusted HR", "Adjusted HR"),
    ("Crude OR", "Adjusted OR"),
    ("Crude HR", "Adjusted HR"),
])
def test_dual_raw_adjusted_forest_blocked_in_pdf(tmp_path, raw_lbl, adj_lbl):
    pdf = tmp_path / f"dual_{raw_lbl.replace(' ', '_')}.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=260)
    _insert_unicode_text(page, (30, 60), raw_lbl, fontsize=9)
    _insert_unicode_text(page, (150, 60), adj_lbl, fontsize=9)
    page.insert_text((30, 120), "Fixed-effect summary", fontsize=9, fontname="helv")
    doc.save(pdf)
    doc.close()

    rep = lint_pdf(pdf, PROFILE_JOURNAL_FINAL)
    assert status_of(rep, "no_defensive_dual_raw_adjusted_forest") == "FAIL"
    assert "no_defensive_dual_raw_adjusted_forest" in rep["summary"]["tier1_failed_rules"]
    assert rep["summary"]["gate"] == "BLOCK"


def test_dual_raw_adjusted_wrapped_and_split_spans_blocked_in_pdf(tmp_path):
    pdf_wrap = tmp_path / "dual_wrap.pdf"
    doc = pymupdf.open()
    p = doc.new_page(width=420, height=260)
    p.insert_text((40, 60), "Unadjusted", fontsize=9, fontname="helv")
    p.insert_text((40, 71), "OR", fontsize=9, fontname="helv")
    p.insert_text((140, 60), "Adjusted", fontsize=9, fontname="helv")
    p.insert_text((140, 71), "OR", fontsize=9, fontname="helv")
    doc.save(pdf_wrap)
    doc.close()
    assert status_of(lint_pdf(pdf_wrap, PROFILE_JOURNAL_FINAL), "no_defensive_dual_raw_adjusted_forest") == "FAIL"

    pdf_split = tmp_path / "dual_split.pdf"
    doc2 = pymupdf.open()
    p2 = doc2.new_page(width=420, height=260)
    p2.insert_text((40, 60), "Raw", fontsize=9, fontname="helv")
    p2.insert_text((60, 60), "r", fontsize=9, fontname="heit")
    p2.insert_text((140, 60), "Partial", fontsize=9, fontname="helv")
    p2.insert_text((171, 60), "r", fontsize=9, fontname="heit")
    doc2.save(pdf_split)
    doc2.close()
    assert status_of(lint_pdf(pdf_split, PROFILE_JOURNAL_FINAL), "no_defensive_dual_raw_adjusted_forest") == "FAIL"


def test_single_estimate_forest_and_benign_terms_pass_pdf(tmp_path):
    pdf = tmp_path / "single_forest.pdf"
    doc = pymupdf.open()
    p = doc.new_page(width=420, height=260)
    p.insert_text((30, 50), "Partial r (P < 0.05)", fontsize=9, fontname="helv")
    p.insert_text((30, 80), "Fixed-effect summary", fontsize=9, fontname="helv")
    p.insert_text((30, 110), "Raw counts", fontsize=9, fontname="helv")
    p.insert_text((30, 140), "BH-adjusted P value", fontsize=9, fontname="helv")
    p.insert_text((30, 170), "Partial response", fontsize=9, fontname="helv")
    doc.save(pdf)
    doc.close()
    rep = lint_pdf(pdf, PROFILE_JOURNAL_FINAL)
    assert status_of(rep, "no_defensive_dual_raw_adjusted_forest") == "PASS"

    pdf_adj = tmp_path / "adj_only_forest.pdf"
    doc2 = pymupdf.open()
    p2 = doc2.new_page(width=420, height=260)
    p2.insert_text((30, 50), "Adjusted OR", fontsize=9, fontname="helv")
    p2.insert_text((30, 80), "Covariate (P < 0.05)", fontsize=9, fontname="helv")
    doc2.save(pdf_adj)
    doc2.close()
    assert status_of(lint_pdf(pdf_adj, PROFILE_JOURNAL_FINAL), "no_defensive_dual_raw_adjusted_forest") == "PASS"


def test_dual_raw_adjusted_forest_source_blocked_and_clean_allowed(tmp_path):
    bad_r = write_src(
        tmp_path,
        "dual_forest.R",
        'p <- ggplot(df, aes(est, y)) +\n'
        '  scale_shape_manual(labels = c("Raw rho", "Partial rho"))\n',
    )
    rep_bad = lint_source(bad_r)
    assert status_of(rep_bad, "code_no_defensive_dual_raw_adjusted_forest") == "FAIL"
    assert rep_bad["summary"]["gate"] == "BLOCK"

    bad_headers = write_src(
        tmp_path,
        "dual_headers.R",
        'headers <- c("Crude HR", "Adjusted HR")\n',
    )
    rep_hdr = lint_source(bad_headers)
    assert status_of(rep_hdr, "code_no_defensive_dual_raw_adjusted_forest") == "FAIL"

    bad_unicode_esc = write_src(
        tmp_path,
        "dual_unicode_esc.R",
        'est_lbl <- c("Raw \\u03c1", "Partial \\u03c1")\n',
    )
    rep_uni = lint_source(bad_unicode_esc)
    assert status_of(rep_uni, "code_no_defensive_dual_raw_adjusted_forest") == "FAIL"

    good_r = write_src(
        tmp_path,
        "single_forest.R",
        '# Raw rho is kept in source table only\n'
        'df$rho_unadjusted <- df$raw_r\n'
        'caption_note <- "Unadjusted OR shown in Table S2; forest shows Adjusted OR"\n'
        'p <- ggplot(df, aes(rho_partial, y)) +\n'
        '  labs(x = "Adjusted OR", y = NULL) +\n'
        '  scale_color_manual(labels = c("Partial rho (P < 0.05)", "Fixed-effect summary"))\n',
    )
    rep_good = lint_source(good_r)
    assert status_of(rep_good, "code_no_defensive_dual_raw_adjusted_forest") == "PASS"
    assert rep_good["summary"]["gate"] == "ALLOW"


def test_top_n_filter_count_on_canvas_blocked_in_pdf_and_source(tmp_path):
    pdf = tmp_path / "top_n_axis.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=260)
    page.insert_text((30, 120), "Top 15 non-responder CAF ligands", fontsize=9, fontname="helv")
    doc.save(pdf)
    doc.close()
    rep_pdf = lint_pdf(pdf, PROFILE_JOURNAL_FINAL)
    f = next(item for item in rep_pdf["findings"] if item["rule"] == "no_nonstandard_plot_legend_or_axis_text")
    assert f["status"] == "FAIL"
    assert any(loc["category"] == "top_n_filter_count_on_canvas" for loc in f["locations"])
    assert rep_pdf["summary"]["gate"] == "BLOCK"

    bad_src = write_src(
        tmp_path,
        "top_n_axis.R",
        'p <- ggplot(df, aes(score, ligand)) + labs(y = "Top 15 prioritized ligands")\n',
    )
    rep_src = lint_source(bad_src)
    assert status_of(rep_src, "code_no_nonstandard_plot_legend_or_axis_text") == "FAIL"
    assert rep_src["summary"]["gate"] == "BLOCK"

    good_src = write_src(
        tmp_path,
        "clean_axis.R",
        'p <- ggplot(df, aes(score, ligand)) + labs(y = "Prioritized CAF ligand")\n',
    )
    rep_ok = lint_source(good_src)
    assert status_of(rep_ok, "code_no_nonstandard_plot_legend_or_axis_text") == "PASS"


def test_mixed_subset_violin_boxplot_reviewed_while_inner_iqr_passes(tmp_path):
    mixed = write_src(
        tmp_path,
        "mixed_vb.R",
        'p <- ggplot() +\n'
        '  geom_violin(data = df_train, aes(grp, val)) +\n'
        '  geom_boxplot(data = df_val, aes(grp, val))\n',
    )
    rep_mixed = lint_source(mixed)
    assert status_of(rep_mixed, "code_no_mixed_subset_violin_boxplot") == "REVIEW"
    assert "code_no_mixed_subset_violin_boxplot" in rep_mixed["summary"]["tier2_review_rules"]
    assert rep_mixed["summary"]["gate"] == "ALLOW"

    inner_iqr = write_src(
        tmp_path,
        "inner_iqr.R",
        'p <- ggplot(df, aes(grp, val)) +\n'
        '  geom_violin(trim = FALSE) +\n'
        '  geom_boxplot(width = 0.16, outlier.shape = NA)\n',
    )
    rep_ok = lint_source(inner_iqr)
    assert status_of(rep_ok, "code_no_mixed_subset_violin_boxplot") == "PASS"
    assert rep_ok["summary"]["gate"] == "ALLOW"
