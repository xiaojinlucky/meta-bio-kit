from __future__ import annotations

from pathlib import Path

import pymupdf
from PIL import Image

from plotagent.figure_lint import StyleProfile, lint_pdf
from plotagent.trim_whitespace import trim_pdf


def test_trim_pdf_removes_excess_whitespace_and_preserves_text_layer(tmp_path: Path) -> None:
    pdf_path = tmp_path / "wide_margins.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=480, height=360)
    # Draw compact figure content inside a small central box so outer margins fail whitespace lint
    page.draw_rect(pymupdf.Rect(140, 110, 340, 250), color=(0.15, 0.15, 0.15), width=1.0)
    page.insert_text((155, 138), "Gene expression", fontsize=10, fontname="helv")
    page.insert_text((155, 228), "Ctrl", fontsize=9, fontname="helv")
    page.insert_text((255, 228), "Treat", fontsize=9, fontname="helv")
    doc.save(pdf_path)
    doc.close()

    profile = StyleProfile(
        name="trim_test",
        min_font_pt=7,
        max_font_pt=12,
        title_max_chars=40,
        line_max_chars=48,
        canvas_min_mm=40,
        canvas_max_mm=180,
    )
    before = lint_pdf(pdf_path, profile)
    before_ws = next(f for f in before["findings"] if f["rule"] == "no_excessive_whitespace")
    assert before_ws["status"] == "FAIL"

    trimmed_pdf = tmp_path / "trimmed.pdf"
    result = trim_pdf(pdf_path, out_path=trimmed_pdf, pad_pt=4.0, sync_png=True, dpi=200)
    assert trimmed_pdf.is_file()
    assert result["synced_png"] is not None
    png_path = Path(result["synced_png"])
    assert png_path.is_file()

    # Vector text layer stays intact and PDF bounds shrank tightly
    doc_after = pymupdf.open(str(trimmed_pdf))
    rect_after = doc_after[0].rect
    extracted = doc_after[0].get_text()
    doc_after.close()
    assert rect_after.width < 240
    assert rect_after.height < 180
    assert "Gene expression" in extracted
    assert "Ctrl" in extracted
    assert "Treat" in extracted

    # Synced PNG aspect ratio matches trimmed PDF aspect ratio
    with Image.open(png_path) as im:
        png_ratio = im.width / im.height
    pdf_ratio = rect_after.width / rect_after.height
    assert abs(png_ratio - pdf_ratio) < 0.05

    after = lint_pdf(trimmed_pdf, profile)
    after_ws = next(f for f in after["findings"] if f["rule"] == "no_excessive_whitespace")
    assert after_ws["status"] == "PASS", after_ws
