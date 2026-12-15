"""Lossless whitespace trimming for scientific PDF and PNG figures.

Usage:
  python -m plotagent.trim_whitespace figure.pdf --sync-png
  python -m plotagent.trim_whitespace figure.pdf --pad-pt 4.0 --out figure_trimmed.pdf
  python -m plotagent.trim_whitespace figure.png --pad-px 16
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pymupdf as fitz
from PIL import Image, ImageChops

PT_PER_MM = 72.0 / 25.4


def _pdf_ink_metrics(page: fitz.Page, dpi: int = 200, white_threshold: int = 245) -> dict[str, Any]:
    scale = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY, alpha=False)
    w, h = pix.width, pix.height
    im = Image.frombytes("L", (w, h), pix.samples)
    bbox = im.point(lambda v: 255 if v < white_threshold else 0).getbbox()
    if not bbox:
        return {"empty": True, "blank_area_pct": 100.0, "margins_pct": {"left": 100.0, "right": 100.0, "top": 100.0, "bottom": 100.0}, "ink_rect_pt": None}
    x0, y0, x1, y1 = bbox
    rect = page.rect
    ink_rect = fitz.Rect(
        rect.x0 + x0 / scale,
        rect.y0 + y0 / scale,
        rect.x0 + x1 / scale,
        rect.y0 + y1 / scale,
    )
    blank = max(0.0, 1.0 - ((x1 - x0) / w) * ((y1 - y0) / h))
    return {
        "empty": False,
        "blank_area_pct": round(blank * 100.0, 1),
        "margins_pct": {
            "left": round(x0 / w * 100.0, 1),
            "right": round((w - x1) / w * 100.0, 1),
            "top": round(y0 / h * 100.0, 1),
            "bottom": round((h - y1) / h * 100.0, 1),
        },
        "ink_rect_pt": ink_rect,
    }


def trim_pdf(
    pdf_path: Path,
    out_path: Path | None = None,
    pad_pt: float = 4.0,
    sync_png: bool = False,
    dpi: int = 300,
) -> dict[str, Any]:
    doc = fitz.open(str(pdf_path))
    if len(doc) == 0:
        doc.close()
        raise ValueError(f"Empty PDF: {pdf_path}")

    before_pages = []
    for page in doc:
        m = _pdf_ink_metrics(page, dpi=200)
        before_pages.append({"blank_area_pct": m["blank_area_pct"], "margins_pct": m["margins_pct"]})

    target = out_path or pdf_path
    tmp = target.with_suffix(".trim_tmp.pdf")
    engine = "pdfCropMargins"
    try:
        from pdfCropMargins import crop as pcm_crop

        doc.close()
        pcm_crop(
            ["-p", "0", "-a", f"-{pad_pt}", "-c", "m", "-o", str(tmp), str(pdf_path)],
            string_io=True,
            quiet=True,
        )
        tmp.replace(target)
    except ImportError:
        engine = "pymupdf_fallback"
        out_doc = fitz.open()
        for pno, page in enumerate(doc):
            m = _pdf_ink_metrics(page, dpi=200)
            orig = page.rect
            if m["empty"] or m["ink_rect_pt"] is None:
                new_rect = orig
            else:
                ink = m["ink_rect_pt"]
                new_rect = fitz.Rect(
                    max(orig.x0, ink.x0 - pad_pt),
                    max(orig.y0, ink.y0 - pad_pt),
                    min(orig.x1, ink.x1 + pad_pt),
                    min(orig.y1, ink.y1 + pad_pt),
                )
            new_page = out_doc.new_page(width=new_rect.width, height=new_rect.height)
            new_page.show_pdf_page(new_page.rect, doc, pno, clip=new_rect)
        out_doc.save(str(tmp), deflate=True)
        out_doc.close()
        doc.close()
        tmp.replace(target)

    doc2 = fitz.open(str(target))
    after_pages = []
    png_out = None
    for idx, page in enumerate(doc2):
        m2 = _pdf_ink_metrics(page, dpi=150)
        after_pages.append({
            "size_mm": [round(page.rect.width / PT_PER_MM, 1), round(page.rect.height / PT_PER_MM, 1)],
            "blank_area_pct": m2["blank_area_pct"],
            "margins_pct": m2["margins_pct"],
        })
        if sync_png and idx == 0:
            png_out = target.with_suffix(".png")
            page.get_pixmap(dpi=dpi, alpha=False).save(str(png_out))
    doc2.close()
    return {
        "kind": "pdf",
        "engine": engine,
        "output": str(target),
        "synced_png": str(png_out) if png_out else None,
        "pad_pt": pad_pt,
        "before": before_pages,
        "after": after_pages,
    }


def trim_png(
    png_path: Path,
    out_path: Path | None = None,
    pad_px: int = 16,
    white_threshold: int = 248,
) -> dict[str, Any]:
    with Image.open(png_path) as im_raw:
        rgb = im_raw.convert("RGB")
        w, h = rgb.size
        bg = Image.new("RGB", (w, h), (255, 255, 255))
        diff = ImageChops.difference(rgb, bg).convert("L")
        bbox = diff.point(lambda v: 255 if v > (255 - white_threshold) else 0).getbbox()
        if not bbox:
            raise ValueError(f"Empty/blank image: {png_path}")
        x0, y0, x1, y1 = bbox
        before_blank = round((1.0 - ((x1 - x0) / w) * ((y1 - y0) / h)) * 100.0, 1)
        nx0 = max(0, x0 - pad_px)
        ny0 = max(0, y0 - pad_px)
        nx1 = min(w, x1 + pad_px)
        ny1 = min(h, y1 + pad_px)
        cropped = im_raw.crop((nx0, ny0, nx1, ny1))
        target = out_path or png_path
        tmp = target.with_suffix(".trim_tmp.png")
        dpi_info = im_raw.info.get("dpi")
        save_kw = {"dpi": dpi_info} if dpi_info else {}
        cropped.save(tmp, format="PNG", **save_kw)
        tmp.replace(target)
        nw, nh = cropped.size
        after_blank = round((1.0 - ((x1 - x0) / nw) * ((y1 - y0) / nh)) * 100.0, 1)
    return {
        "kind": "png",
        "output": str(target),
        "pad_px": pad_px,
        "before_size_px": [w, h],
        "after_size_px": [nw, nh],
        "before_blank_area_pct": before_blank,
        "after_blank_area_pct": after_blank,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lossless whitespace trimmer for scientific PDF/PNG figures")
    ap.add_argument("files", nargs="+", type=Path, help="One or more PDF or PNG files")
    ap.add_argument("--out", type=Path, help="Output path (only when passing a single input file)")
    ap.add_argument("--pad-pt", type=float, default=4.0, help="Uniform breathing margin for PDF in pt (default: 4.0)")
    ap.add_argument("--pad-px", type=int, default=16, help="Uniform breathing margin for PNG in px (default: 16)")
    ap.add_argument("--sync-png", action="store_true", help="For PDF inputs, also render a matching tightly-trimmed PNG")
    ap.add_argument("--dpi", type=int, default=300, help="DPI for --sync-png (default: 300)")
    args = ap.parse_args(argv)

    if args.out and len(args.files) != 1:
        ap.error("--out can only be used with a single input file")

    results = []
    for f in args.files:
        suf = f.suffix.lower()
        if suf == ".pdf":
            results.append(trim_pdf(f, out_path=args.out, pad_pt=args.pad_pt, sync_png=args.sync_png, dpi=args.dpi))
        elif suf in (".png", ".jpg", ".jpeg"):
            results.append(trim_png(f, out_path=args.out, pad_px=args.pad_px))
        else:
            raise ValueError(f"Unsupported file type: {f}")

    print(json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

