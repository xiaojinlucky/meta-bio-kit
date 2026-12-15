from __future__ import annotations

import re
import tomllib
from pathlib import Path

from plotagent.paths import packaged_skill_dir

ROOT = Path(__file__).resolve().parents[1]

# Forbidden internal / project-specific / deprecated markers built programmatically
FORBIDDEN_MARKERS = [
    ("personal_user", "jin" + "qc"),
    ("remote_mount", "/" + "hwdata"),
    ("remote_host", "work-" + "node"),
    ("win_admin", "Admini" + "strator"),
    ("win_desktop", "D:\\" + "Desktop"),
    ("lab_name_zh", "张泽" + "民"),
    ("lab_name_en", "zhang-" + "zemin"),
    ("inst_name", "BIO" + "PIC"),
    ("legacy_stage_tissue", "K2 pan" + "creas"),
    ("legacy_filter_str", "KO + K3"),
    ("legacy_spoiler", "K2 pe" + "ak"),
    ("proxy_domain", "r.jina" + ".ai"),
    ("retired_cli", "review-" + "candidates"),
    ("retired_renderer", "local " + "renderer"),
    ("retired_mcp", "resource_" + "mcp"),
    ("retired_fn", "render_" + "figure"),
    ("legacy_regex", "drg" + r"\s*<\s*1%"),
    ("archive_dir", "PlotAgent_" + "archive"),
]


def _public_text_files() -> list[Path]:
    files: list[Path] = []
    for name in ("SKILL.md", "README.md", "pyproject.toml", "THIRD_PARTY_NOTICES.txt"):
        p = ROOT / name
        if p.is_file():
            files.append(p)
    for sub in ("references", "src/plotagent", "scripts/sfl_bridge"):
        d = ROOT / sub
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    files.append(p)
    return files


def test_public_files_contain_no_private_or_deprecated_leaks() -> None:
    hits: list[str] = []
    for f in _public_text_files():
        text = f.read_text(encoding="utf-8", errors="replace")
        for label, marker in FORBIDDEN_MARKERS:
            if marker.lower() in text.lower():
                hits.append(f"{f.relative_to(ROOT)} matched {label}")
    assert not hits, f"Forbidden leak markers detected: {hits}"


def test_no_raw_or_third_party_case_library_bundled() -> None:
    assert not (ROOT / "case_library").exists()
    # Inside the open-source meta-bio-kit git checkout, raw/ and case_library_backups/ must stay absent
    if (ROOT.parent / ".git").exists() or (ROOT / ".git").exists():
        assert not (ROOT / "raw").exists()
        assert not (ROOT / "case_library_backups").exists()


def test_third_party_notices_discloses_external_copyleft_deps() -> None:
    notices = (ROOT / "THIRD_PARTY_NOTICES.txt").read_text(encoding="utf-8")
    assert "PyMuPDF" in notices and "AGPL-3.0" in notices
    assert "pdfCropMargins" in notices and "GPL-3.0" in notices
    assert "xuzhougeng/ScientificFigureLibrary" in notices
    assert "openbiox/Bizard" in notices


def test_skill_links_pyproject_scripts_and_paths() -> None:
    skill_dir = packaged_skill_dir()
    assert skill_dir.is_dir()
    assert (skill_dir / "SKILL.md").is_file()

    skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    for ref in sorted((skill_dir / "references").glob("*.md")):
        assert f"references/{ref.name}" in skill_text

    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    scripts = pyproject["project"]["scripts"]
    assert scripts["plotagent-figure-lint"] == "plotagent.figure_lint:main"
    assert scripts["plotagent-trim-whitespace"] == "plotagent.trim_whitespace:main"
    assert not re.search(r"\b(?:codex|claude|chatgpt|openai|anthropic|windsurf|gemini|Cursor)\b", skill_text, re.I)
