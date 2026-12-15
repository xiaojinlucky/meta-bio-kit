from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BRIDGE_DIR = ROOT / "scripts" / "sfl_bridge"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_prepare_local_cases_supports_simple_and_card_layouts(tmp_path: Path) -> None:
    prep = _load_module("prepare_local_cases", BRIDGE_DIR / "prepare_local_cases.py")

    cases_dir = tmp_path / "my_cases"
    # 1. Simple layout folder
    c1 = cases_dir / "bubble_hmp"
    c1.mkdir(parents=True)
    img1 = c1 / "preview.png"
    Image.new("RGB", (120, 90), (240, 245, 250)).save(img1)
    (c1 / "plot.R").write_text("library(ggplot2)\nlibrary(ComplexHeatmap)\n", encoding="utf-8")
    (c1 / "sample.tsv").write_text("gene\texpr\nA\t1.2\n", encoding="utf-8")
    (c1 / "meta.json").write_text(
        json.dumps(
            {
                "title": "Bubble expression matrix",
                "family": "HMP",
                "layout": "single_panel",
                "tags": ["bubble", "matrix"],
                "rights_status": "allowed",
                "citation": "https://doi.org/10.1016/j.cell.2024.01.001",
            }
        ),
        encoding="utf-8",
    )

    # 2. Structured resource_card.json folder
    c2 = cases_dir / "volcano_case"
    (c2 / "code").mkdir(parents=True)
    img2 = c2 / "main_figure.png"
    Image.new("RGB", (100, 100), (255, 255, 255)).save(img2)
    (c2 / "code" / "volcano.py").write_text("import matplotlib\nimport pandas as pd\n", encoding="utf-8")
    (c2 / "resource_card.json").write_text(
        json.dumps(
            {
                "resource_id": "VOL-TEST-0001",
                "figure_family_code": "VOL",
                "figure_family_name": "Volcano",
                "figure_subtype_name": "Effect Volcano",
                "language": "Python",
                "default_single_panel_eligible": True,
                "rights_status": "restricted",
                "files": {"main_figure": "main_figure.png", "code": ["code/volcano.py"], "data": []},
            }
        ),
        encoding="utf-8",
    )

    # 3. Incomplete case (missing script) should be skipped cleanly
    c3 = cases_dir / "no_script"
    c3.mkdir(parents=True)
    Image.new("RGB", (60, 60), (255, 255, 255)).save(c3 / "preview.png")

    out_dir = tmp_path / "out"
    summary = prep.prepare_cases(cases_dir, out_dir, source_prefix="mylab")
    assert summary["totalCases"] == 2
    assert summary["skippedCount"] == 1
    assert summary["byFamily"] == {"HMP": 1, "VOL": 1}

    candidates = json.loads((out_dir / "candidates.json").read_text(encoding="utf-8"))
    assert len(candidates) == 2
    for cand in candidates:
        assert cand["assetKind"] == "visual_reference"
        assert cand["visualAssets"][0]["rights"]["distribution"] == "local_only"
        assert cand["primaryVisualAssetId"] == "source-image"

    manifest = json.loads((out_dir / "data-manifests" / "mylab-bubble-hmp-data-manifest.json").read_text(encoding="utf-8"))
    expected_sha = hashlib.sha256(img1.read_bytes()).hexdigest()
    assert manifest["mainFigure"]["sha256"] == expected_sha
    assert manifest["literatureDois"] == ["10.1016/j.cell.2024.01.001"]
    assert (out_dir / "LOCAL_GUIDE.md").is_file()
    assert (out_dir / "LOCAL_SEARCH.md").is_file()


def test_collect_bizard_offline_helpers(tmp_path: Path) -> None:
    cb = _load_module("collect_bizard", BRIDGE_DIR / "collect_bizard.py")

    csv_text = (
        "\ufeffId,Level1,Level2,Type,Title,Image_url,Tutorial_url\n"
        "81,OMICS,Heatmap,ComplexHeatmap,Clustered expression heatmap,"
        "https://raw.githubusercontent.com/openbiox/Bizard/main/images/0081.png,"
        "https://openbiox.github.io/Bizard/Omics/Heatmap.html#section\n"
    )
    rows = cb.parse_gallery_rows(csv_text)
    assert len(rows) == 1
    assert rows[0]["Id"] == "81"
    assert cb.tutorial_url_to_repo_path(rows[0]["Tutorial_url"]) == "Omics/Heatmap.qmd"

    fake_img = tmp_path / "0081.png"
    fake_img.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    fake_qmd = tmp_path / "Heatmap.qmd"
    fake_qmd.write_text("library(ComplexHeatmap)\nlibrary(circlize)\n", encoding="utf-8")

    cand = cb.build_bizard_candidate(
        rows[0],
        commit=cb.DEFAULT_COMMIT,
        image_path=fake_img,
        image_sha256=cb.sha256_bytes(fake_img.read_bytes()),
        tutorial_path=fake_qmd,
        tutorial_source_rel="Omics/Heatmap.qmd",
        tutorial_sha256=cb.sha256_bytes(fake_qmd.read_bytes()),
        packages=cb.extract_packages_from_tutorial(fake_qmd.read_text(encoding="utf-8"), "R"),
    )
    assert cand["templateId"] == "bizard-0081"
    assert cand["language"] == "R"
    assert cand["assetKind"] == "visual_reference"
    assert cand["visualAssets"][0]["rights"]["distribution"] == "local_only"
    assert "ComplexHeatmap" in cand["packages"]


def test_publish_to_sfl_mjs_syntax_and_help() -> None:
    node = shutil.which("node")
    assert node is not None, "node executable is required to test publish_to_sfl.mjs"
    script = BRIDGE_DIR / "publish_to_sfl.mjs"
    res_check = subprocess.run([node, "--check", str(script)], capture_output=True, text=True)
    assert res_check.returncode == 0, res_check.stderr

    res_help = subprocess.run([node, str(script), "--help"], capture_output=True, text=True)
    assert res_help.returncode == 0
    assert "--candidates" in res_help.stdout
    assert "--mode preflight|publish" in res_help.stdout
