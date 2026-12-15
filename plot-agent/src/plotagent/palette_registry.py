"""Source-neutral palette candidates for geometry-first figure rendering."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from .paths import package_data


DEFAULT_REGISTRY_PATH = package_data("accepted_palettes.yaml")
STATUS_ORDER = ("ACCEPT",)
TERMINAL_STATUSES = ("ACCEPT",)
PRIVATE_KEYS = frozenset({"source", "source_id", "source_url", "source_path", "owner", "account", "repository", "provenance", "lineage"})


class PaletteRegistryError(ValueError):
    """Raised when the palette candidate contract is invalid."""


def _read(path: Path) -> dict[str, Any]:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        raise PaletteRegistryError(f"palette registry cannot be read: {path}") from exc
    if not isinstance(document, dict) or document.get("status_order") != list(STATUS_ORDER):
        raise PaletteRegistryError("accepted palette registry is invalid")
    return document


def _assert_source_neutral(value: Any) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).casefold() in PRIVATE_KEYS:
                raise PaletteRegistryError(f"palette registry contains a private key: {key}")
            _assert_source_neutral(item)
    elif isinstance(value, list):
        for item in value:
            _assert_source_neutral(item)


class PaletteRegistry:
    """Load and rank palette families without retaining their discovery source."""

    def __init__(self, path: str | Path = DEFAULT_REGISTRY_PATH) -> None:
        self.path = Path(path).expanduser().resolve(strict=True)
        self.document = _read(self.path)
        _assert_source_neutral(self.document)
        statuses = tuple(self.document.get("status_order", []))
        if statuses != STATUS_ORDER:
            raise PaletteRegistryError("palette status order must be ACCEPT-only")
        candidates = self.document.get("candidates")
        if not isinstance(candidates, list) or len(candidates) < 8:
            raise PaletteRegistryError("accepted palette registry is incomplete")
        self.candidates = {row["palette_id"]: copy.deepcopy(row) for row in candidates}
        if len(self.candidates) != len(candidates):
            raise PaletteRegistryError("palette IDs must be unique")
        self._status_rank = {status: index for index, status in enumerate(STATUS_ORDER)}
        self._validate_contract()

    def _validate_contract(self) -> None:
        policy = self.document.get("policy", {})
        terminal_statuses = tuple(policy.get("terminal_statuses", []))
        if set(terminal_statuses) != set(TERMINAL_STATUSES):
            raise PaletteRegistryError("palette terminal statuses must be ACCEPT-only")
        if any(candidate["status"] not in TERMINAL_STATUSES for candidate in self.candidates.values()):
            raise PaletteRegistryError("palette visual gate contains non-terminal candidate statuses")
        bands = policy.get("capacity_bands", {})
        expected_bands = {"small", "medium", "large"}
        if set(bands) != expected_bands:
            raise PaletteRegistryError("palette capacity bands must define small, medium, and large")
        for candidate in self.candidates.values():
            capacity = candidate["capacity"]
            band = candidate["capacity_band"]
            limits = bands[band]
            if "min" in limits and capacity < limits["min"]:
                raise PaletteRegistryError(f"palette capacity band is inconsistent: {candidate['palette_id']}")
            if "max" in limits and capacity > limits["max"]:
                raise PaletteRegistryError(f"palette capacity band is inconsistent: {candidate['palette_id']}")
            if set(candidate["review_surfaces"]) != set(policy.get("required_review_queries", [])):
                raise PaletteRegistryError(f"palette review surfaces are incomplete: {candidate['palette_id']}")
        coverage = policy.get("required_coverage", {})
        missing = sorted({palette_id for palette_ids in coverage.values() for palette_id in palette_ids if palette_id not in self.candidates})
        if missing:
            raise PaletteRegistryError(f"palette coverage references unknown candidates: {', '.join(missing)}")
        accepted_coverage = policy.get("accepted_coverage", {})
        missing_accepted = sorted({palette_id for palette_ids in accepted_coverage.values() for palette_id in palette_ids if palette_id not in self.candidates})
        if missing_accepted:
            raise PaletteRegistryError(f"palette accepted coverage references unknown candidates: {', '.join(missing_accepted)}")
        coverage_gaps = set(policy.get("coverage_gaps", []))
        if not coverage_gaps.issubset(coverage):
            raise PaletteRegistryError("palette coverage gaps must be named required coverage bands")
        if set(policy.get("capacity_semantics", {})) != {"capacity", "qualitative_capacity", "continuous_resolution"}:
            raise PaletteRegistryError("palette capacity semantics must separate legacy, qualitative, and continuous fields")
        for coverage_name, palette_ids in accepted_coverage.items():
            if coverage_name in coverage_gaps and palette_ids:
                raise PaletteRegistryError(f"palette coverage gap is not empty: {coverage_name}")
            if any(self.candidates[palette_id]["status"] != "ACCEPT" for palette_id in palette_ids):
                raise PaletteRegistryError(f"palette accepted coverage contains a non-ACCEPT candidate: {coverage_name}")

    def status(self) -> dict[str, Any]:
        counts = {status: 0 for status in STATUS_ORDER}
        for row in self.candidates.values():
            counts[row["status"]] += 1
        return {
            "schema_version": "plotagent.palette_registry_status.v1",
            "candidate_count": len(self.candidates),
            "status_counts": counts,
            "terminal_statuses": list(TERMINAL_STATUSES),
            "accept_requires_real_render": True,
            "required_review_queries": ["UMAP", "volcano", "heatmap", "violin"],
            "required_coverage": copy.deepcopy(self.document["policy"]["required_coverage"]),
            "accepted_coverage": copy.deepcopy(self.document["policy"].get("accepted_coverage", {})),
            "coverage_gaps": list(self.document["policy"].get("coverage_gaps", [])),
            "capacity_semantics": copy.deepcopy(self.document["policy"]["capacity_semantics"]),
            "validation_dimensions": copy.deepcopy(self.document["policy"]["validation_dimensions"]),
            "community_is_not_authority": bool(self.document["policy"].get("community_is_not_authority")),
        }

    def _canonical_coverage(self, coverage: str) -> str:
        coverage_key = coverage.casefold().strip()
        coverage_names = {str(name).casefold(): str(name) for name in self.document["policy"]["required_coverage"]}
        if coverage_key not in coverage_names:
            raise PaletteRegistryError(f"unknown palette coverage request: {coverage}")
        return coverage_names[coverage_key]

    @staticmethod
    def _coverage_gap_result(coverage: str) -> dict[str, Any]:
        return {
            "result_kind": "coverage_gap",
            "status": "COVERAGE_GAP",
            "coverage": coverage,
            "accepted_candidates": [],
            "source_neutral": True,
            "message": "accepted palette coverage is intentionally unresolved",
        }

    @staticmethod
    def _candidate_capacity(candidate: dict[str, Any], *, role: str, domain: str) -> int:
        if role in {"qualitative", "accent", "categorical"} or domain in {"categorical", "composition"}:
            return int(candidate["qualitative_capacity"])
        if role in {"sequential", "diverging", "cyclic"} or domain in {"continuous", "heatmap"}:
            return int(candidate["continuous_resolution"])
        return max(int(candidate["qualitative_capacity"]), int(candidate["continuous_resolution"]))

    def search(
        self,
        *,
        role: str = "",
        domain: str = "",
        capacity: int = 0,
        limit: int = 12,
        coverage: str = "",
        include_rejected: bool = False,
    ) -> list[dict[str, Any]]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise PaletteRegistryError("limit must be between 1 and 100")
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 0:
            raise PaletteRegistryError("capacity must be a non-negative integer")
        if not isinstance(include_rejected, bool):
            raise PaletteRegistryError("include_rejected must be a boolean")
        role_key = role.casefold().strip()
        domain_key = domain.casefold().strip()
        coverage_key = self._canonical_coverage(coverage) if coverage else ""
        coverage_gaps = set(self.document["policy"].get("coverage_gaps", []))
        if coverage_key in coverage_gaps or domain_key == "composition":
            return [self._coverage_gap_result(coverage_key or "composition")]
        large_min = int(self.document["policy"]["capacity_bands"]["large"]["min"])
        if role_key in {"qualitative", "accent", "categorical"} and capacity >= large_min:
            return [self._coverage_gap_result("categorical_large")]
        allowed_ids = set(self.document["policy"].get("accepted_coverage", {}).get(coverage_key, [])) if coverage_key else None
        allowed_statuses = set(TERMINAL_STATUSES if include_rejected else ("ACCEPT",))
        rows = []
        for candidate in self.candidates.values():
            if candidate["status"] not in allowed_statuses:
                continue
            if allowed_ids is not None and candidate["palette_id"] not in allowed_ids:
                continue
            if role_key and role_key not in {str(item).casefold() for item in candidate["roles"]}:
                continue
            if domain_key and domain_key not in {str(item).casefold() for item in candidate["domains"]}:
                continue
            candidate_capacity = self._candidate_capacity(candidate, role=role_key, domain=domain_key)
            if capacity and candidate_capacity < capacity:
                continue
            score = (3 if role_key else 0) + (2 if domain_key else 0) + (1 if capacity else 0)
            capacity_fit = 1 if capacity and candidate_capacity == capacity else 0
            surplus = max(candidate_capacity - capacity, 0) if capacity else 0
            rows.append((self._status_rank[candidate["status"]], -score, -capacity_fit, surplus, candidate["palette_id"], candidate))
        rows.sort(key=lambda item: item[:4])
        return [copy.deepcopy(item[-1]) for item in rows[:limit]]


__all__ = ["PaletteRegistry", "PaletteRegistryError", "STATUS_ORDER", "TERMINAL_STATUSES"]
