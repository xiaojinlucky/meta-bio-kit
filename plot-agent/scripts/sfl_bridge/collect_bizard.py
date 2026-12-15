#!/usr/bin/env python3
"""Collect open-source Bizard gallery assets directly from upstream into a local staging directory.

This script only downloads public metadata, preview images, and Quarto tutorials from
https://github.com/openbiox/Bizard (without executing any plotting code) and writes
`bizard-candidates.json` for local import into Scientific Figure Library (SFL).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import io
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_COMMIT = "26ca37f2967142e05701bb88e84662fefaae04a1"
UPSTREAM_REPO = "https://github.com/openbiox/Bizard"
UPSTREAM_LICENSE = "CC-BY-NC (upstream declaration; local_only)"
BIZARD_CATEGORY_ZH = {
    "BASICS": "基础图形",
    "OMICS": "组学图形",
    "CLINICS": "临床图形",
    "HIPLOT": "Hiplot图例",
    "PYTHON": "Python示例",
    "JULIA": "Julia示例",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_gallery_rows(csv_text: str) -> list[dict[str, str]]:
    """Parse upstream `gallery_data.csv` text into normalized row dicts."""
    cleaned = csv_text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(cleaned))
    rows: list[dict[str, str]] = []
    for raw_row in reader:
        row = {(k or "").strip(): (v or "").strip() for k, v in raw_row.items() if k is not None}
        if any(row.values()):
            rows.append(row)
    return rows


def infer_image_mime(suffix: str) -> str:
    ext = suffix.lower()
    if ext in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    if ext == ".gif":
        return "image/gif"
    return "image/png"


def extract_packages_from_tutorial(text: str, language: str) -> list[str]:
    if language == "Python":
        pkgs = set(re.findall(r"^\s*(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)", text, re.MULTILINE))
    elif language == "Julia":
        pkgs = set(re.findall(r"^\s*(?:using|import)\s+([A-Za-z_][A-Za-z0-9_]*)", text, re.MULTILINE))
    else:
        pkgs = set(re.findall(r"(?:library|require)\(\s*[\"']?([A-Za-z][A-Za-z0-9._]+)", text))
    return sorted(pkgs)[:50]


def tutorial_url_to_repo_path(tutorial_url: str) -> str:
    """Resolve an upstream Bizard tutorial URL or relative path to a repository `.qmd` path."""
    base = tutorial_url.split("#", 1)[0].strip()
    if not base:
        return ""
    if "://" not in base:
        rel = base.lstrip("/")
    else:
        parsed = urllib.parse.urlparse(base)
        path = urllib.parse.unquote(parsed.path)
        if "/Bizard/" in path:
            rel = path.split("/Bizard/", 1)[1].lstrip("/")
        else:
            rel = path.lstrip("/")
    if rel.endswith(".html"):
        rel = rel[:-5] + ".qmd"
    return rel


def build_bizard_candidate(
    row: dict[str, str],
    *,
    commit: str,
    image_path: Path | None = None,
    image_sha256: str = "",
    image_mime: str = "",
    tutorial_path: Path | None = None,
    tutorial_source_rel: str = "",
    tutorial_sha256: str = "",
    effective_image_url: str = "",
    packages: list[str] | None = None,
) -> dict[str, Any]:
    """Build a schema-compliant SFL candidate record from a Bizard gallery row."""
    raw_id = str(row.get("Id") or row.get("id") or "").strip()
    padded = raw_id.zfill(4) if raw_id.isdigit() else (re.sub(r"[^a-zA-Z0-9_-]+", "-", raw_id).strip("-") or "item")
    template_id = f"bizard-{padded}"

    level1 = str(row.get("Level1") or "BASICS").strip().upper()
    level2 = str(row.get("Level2") or "").strip()
    fig_type = str(row.get("Type") or "").strip()
    title_raw = str(row.get("Title") or fig_type or level2 or template_id).strip()
    title_zh = f"Bizard {title_raw} ({padded})"

    language = "Python" if level1 == "PYTHON" else "Julia" if level1 == "JULIA" else "R"
    cat_zh = BIZARD_CATEGORY_ZH.get(level1, level1)
    plot_family = fig_type or level2 or cat_zh

    img_url = effective_image_url or str(row.get("Image_url") or "")
    if not image_mime:
        ext = Path(urllib.parse.urlparse(img_url).path).suffix if img_url else ".png"
        image_mime = infer_image_mime(ext or ".png")

    rights = {
        "license": UPSTREAM_LICENSE,
        "distribution": "local_only",
        "attribution": f"openbiox/Bizard contributors; {UPSTREAM_REPO}",
    }

    visual_assets = [
        {
            "assetId": "source-image",
            "sourcePath": str(image_path.resolve()) if image_path else "",
            "visualRole": "source_reference",
            "mediaType": image_mime,
            "origin": {
                "url": img_url or f"{UPSTREAM_REPO}/tree/{commit}",
                "sha256": image_sha256,
                "commit": commit,
            },
            "rights": rights,
        }
    ]

    reference_assets: list[dict[str, Any]] = []
    if tutorial_path is not None and tutorial_path.exists():
        tut_rel = tutorial_source_rel or tutorial_url_to_repo_path(str(row.get("Tutorial_url") or ""))
        reference_assets.append(
            {
                "assetId": "source-tutorial",
                "sourcePath": str(tutorial_path.resolve()),
                "mediaType": "text/plain",
                "origin": {
                    "url": f"{UPSTREAM_REPO}/blob/{commit}/{tut_rel}" if tut_rel else UPSTREAM_REPO,
                    "tutorialAnchor": str(row.get("Tutorial_url") or ""),
                    "commit": commit,
                    "sha256": tutorial_sha256,
                },
                "rights": rights,
            }
        )

    pkg_list = list(packages or [])
    tags = list(
        dict.fromkeys(
            t
            for t in ["Bizard", "openbiox", level1, cat_zh, level2, fig_type, language, *pkg_list]
            if str(t).strip()
        )
    )[:35]

    desc = (
        f"openbiox/Bizard 图例 {padded}（分类：{cat_zh}"
        + (f" / {level2}" if level2 else "")
        + (f"，图型：{fig_type}" if fig_type else "")
        + f"，语言：{language}）。"
        + (f"核心依赖：{', '.join(pkg_list[:8])}。" if pkg_list else "")
        + "仅保存在本地 SFL 库（local_only），教程代码未在本轮执行。"
    )

    return {
        "mode": "create",
        "templateId": template_id,
        "title": title_zh,
        "titleEn": title_raw,
        "scientificQuestion": f"How to plot {title_raw} cleanly in {language}?",
        "description": desc,
        "application": f"适用于 {cat_zh} 场景下的 {title_raw} 可视化参考。",
        "dataProfile": "详见关联教程文本中的示例数据结构，改用你自己的项目数据前需核对统计单位与分组口径。",
        "visualProfile": f"上游分类：{level1}/{level2 or '-'}；图型：{fig_type or '-'}；语言：{language}。",
        "tags": tags,
        "packages": pkg_list,
        "license": UPSTREAM_LICENSE,
        "assetKind": "visual_reference",
        "language": language,
        "plotFamily": plot_family,
        "codeStatus": "none",
        "executionStatus": "not_run",
        "visualAssets": visual_assets,
        "referenceAssets": reference_assets,
        "primaryVisualAssetId": "source-image",
        "intake": {
            "adapterId": "bizard-gallery-bridge",
            "importId": f"bizard-{commit[:8]}-{padded}",
        },
        "provenance": {
            "repository": UPSTREAM_REPO,
            "commit": commit,
            "originalGalleryRow": {k: v for k, v in row.items() if k != "imagePath"},
            "tutorialSourcePath": tutorial_source_rel,
            "tutorialSha256": tutorial_sha256,
            "assetScope": "local_only",
            "licenseDeclaration": UPSTREAM_LICENSE,
        },
        "validationState": {
            "schema": "figure-library.validation-state.v1",
            "plotExecution": {"status": "not_run", "scope": "unknown"},
            "upstreamWorkflow": {"status": "not_run", "scope": "Tutorial text stored without execution."},
            "scientificValidation": {"status": "not_assessed"},
        },
    }


def _fetch_bytes(url: str, timeout: int = 30) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "PlotAgent-SFL-Bridge/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.geturl()


def _fetch_catalog_csv(commit: str) -> tuple[str, str]:
    raw_base = f"https://raw.githubusercontent.com/openbiox/Bizard/{commit}/"
    for candidate_rel in ("files/gallery_data.csv", "gallery_data.csv"):
        url = raw_base + candidate_rel
        try:
            data, effective = _fetch_bytes(url)
            return data.decode("utf-8", errors="replace"), effective
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                continue
            raise
    raise FileNotFoundError(f"Could not find gallery_data.csv in {UPSTREAM_REPO} at {commit}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Collect openbiox/Bizard assets for local SFL ingestion")
    ap.add_argument("--out-dir", type=Path, required=True, help="Directory to stage images, tutorials, and candidates JSON")
    ap.add_argument("--commit", default=DEFAULT_COMMIT, help=f"Upstream Bizard commit or branch (default: {DEFAULT_COMMIT})")
    ap.add_argument("--csv", type=Path, help="Optional local gallery_data.csv path instead of fetching from GitHub")
    ap.add_argument("--max-items", type=int, default=0, help="Optional limit on collected entries (0 = all)")
    ap.add_argument("--workers", type=int, default=8, help="Parallel download workers (default: 8)")
    ap.add_argument("--skip-tutorials", action="store_true", help="Only fetch preview images and metadata")
    args = ap.parse_args(argv)

    out_dir = args.out_dir.resolve()
    images_dir = out_dir / "images"
    tutorials_dir = out_dir / "tutorials"
    images_dir.mkdir(parents=True, exist_ok=True)
    if not args.skip_tutorials:
        tutorials_dir.mkdir(parents=True, exist_ok=True)

    if args.csv:
        csv_text = args.csv.read_text(encoding="utf-8-sig")
        csv_source = str(args.csv.resolve())
    else:
        csv_text, csv_source = _fetch_catalog_csv(args.commit)
    (out_dir / "gallery_data.csv").write_text(csv_text, encoding="utf-8")

    rows = parse_gallery_rows(csv_text)
    if args.max_items > 0:
        rows = rows[: args.max_items]

    raw_base = f"https://raw.githubusercontent.com/openbiox/Bizard/{args.commit}/"

    def collect_image(row: dict[str, str]) -> dict[str, Any]:
        rid = str(row.get("Id") or row.get("id") or "0").strip()
        padded = rid.zfill(4) if rid.isdigit() else re.sub(r"[^a-zA-Z0-9_-]+", "-", rid).strip("-")
        img_url = str(row.get("Image_url") or "").strip()
        if not img_url:
            return {"row": row, "ok": False, "error": "missing Image_url"}
        ext = Path(urllib.parse.urlparse(img_url).path).suffix.lower() or ".png"
        if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            ext = ".png"
        dst = images_dir / f"{padded}{ext}"
        try:
            if dst.exists():
                data = dst.read_bytes()
                effective = img_url
            else:
                try:
                    data, effective = _fetch_bytes(img_url)
                except Exception:
                    parsed = urllib.parse.urlparse(img_url)
                    if "/images/" in parsed.path:
                        rel_img = "images/" + parsed.path.split("/images/", 1)[1].lstrip("/")
                        data, effective = _fetch_bytes(raw_base + urllib.parse.quote(rel_img, safe="/"))
                    else:
                        raise
                dst.write_bytes(data)
            return {
                "row": row,
                "ok": True,
                "path": dst,
                "sha256": sha256_bytes(data),
                "mime": infer_image_mime(dst.suffix),
                "effective_url": effective,
            }
        except Exception as exc:
            return {"row": row, "ok": False, "error": f"{type(exc).__name__}: {exc}"}

    image_results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(collect_image, row) for row in rows]
        for fut in concurrent.futures.as_completed(futures):
            image_results.append(fut.result())

    tutorial_cache: dict[str, dict[str, Any]] = {}
    if not args.skip_tutorials:
        unique_rels = sorted(
            {
                tutorial_url_to_repo_path(str(r.get("Tutorial_url") or ""))
                for r in rows
                if tutorial_url_to_repo_path(str(r.get("Tutorial_url") or ""))
            }
        )

        def collect_tutorial(rel: str) -> tuple[str, dict[str, Any]]:
            dst = tutorials_dir / rel
            try:
                if dst.exists():
                    data = dst.read_bytes()
                else:
                    data, _ = _fetch_bytes(raw_base + urllib.parse.quote(rel, safe="/"))
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(data)
                return rel, {"ok": True, "path": dst, "sha256": sha256_bytes(data), "text": data.decode("utf-8", errors="replace")}
            except Exception as exc:
                return rel, {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            for rel, info in pool.map(collect_tutorial, unique_rels):
                tutorial_cache[rel] = info

    candidates: list[dict[str, Any]] = []
    failed_images: list[dict[str, str]] = []
    image_results.sort(key=lambda item: (str(item["row"].get("Id") or "").zfill(8)))
    for item in image_results:
        row = item["row"]
        if not item["ok"]:
            failed_images.append({"id": str(row.get("Id") or ""), "error": str(item.get("error") or "")})
            continue
        tut_rel = tutorial_url_to_repo_path(str(row.get("Tutorial_url") or ""))
        tut_info = tutorial_cache.get(tut_rel) if tut_rel else None
        tut_path = tut_info["path"] if tut_info and tut_info.get("ok") else None
        tut_sha = tut_info["sha256"] if tut_info and tut_info.get("ok") else ""
        lang = "Python" if str(row.get("Level1") or "").upper() == "PYTHON" else "Julia" if str(row.get("Level1") or "").upper() == "JULIA" else "R"
        pkgs = extract_packages_from_tutorial(tut_info.get("text", ""), lang) if tut_info and tut_info.get("ok") else []
        candidates.append(
            build_bizard_candidate(
                row,
                commit=args.commit,
                image_path=item["path"],
                image_sha256=item["sha256"],
                image_mime=item["mime"],
                tutorial_path=tut_path,
                tutorial_source_rel=tut_rel if tut_path else "",
                tutorial_sha256=tut_sha,
                effective_image_url=item["effective_url"],
                packages=pkgs,
            )
        )

    candidates_path = out_dir / "bizard-candidates.json"
    candidates_path.write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "repository": UPSTREAM_REPO,
        "commit": args.commit,
        "catalogSource": csv_source,
        "requestedRows": len(rows),
        "candidatesWritten": len(candidates),
        "imagesFailedCount": len(failed_images),
        "failedImages": failed_images[:20],
        "tutorialsAvailable": sum(1 for v in tutorial_cache.values() if v.get("ok")),
        "candidatesFile": str(candidates_path),
    }
    (out_dir / "collection-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if candidates else 1


if __name__ == "__main__":
    raise SystemExit(main())
