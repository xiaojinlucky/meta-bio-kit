"""Locate packaged product data with importlib.resources."""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path


def package_data(*parts: str) -> Path:
    resource = files("plotagent").joinpath("data", *parts)
    return Path(str(resource))


def package_text(*parts: str) -> str:
    return files("plotagent").joinpath("data", *parts).read_text(encoding="utf-8")


def packaged_skill_dir() -> Path:
    bundled = package_data("skill")
    if bundled.is_dir():
        return bundled
    repo_root = Path(__file__).resolve().parents[2]
    if (repo_root / "SKILL.md").is_file():
        return repo_root
    return bundled
