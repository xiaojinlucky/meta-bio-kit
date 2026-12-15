from __future__ import annotations

from plotagent.palette_registry import PaletteRegistry, STATUS_ORDER, TERMINAL_STATUSES


def test_palette_registry_has_candidates_and_terminal_visual_gate() -> None:
    registry = PaletteRegistry()
    status = registry.status()
    assert status["candidate_count"] >= 8
    assert tuple(registry.document["status_order"]) == STATUS_ORDER
    assert status["status_counts"]["ACCEPT"] == 8
    assert status["status_counts"].get("REJECT", 0) == 0
    assert status["terminal_statuses"] == list(TERMINAL_STATUSES)
    assert sum(status["status_counts"][key] for key in TERMINAL_STATUSES) == status["candidate_count"]
    assert status["accept_requires_real_render"] is True


def test_palette_search_is_role_and_domain_aware() -> None:
    registry = PaletteRegistry()
    rows = registry.search(role="diverging", domain="continuous", capacity=12, limit=20)
    assert rows
    assert all(row["status"] == "ACCEPT" for row in rows)
    assert all("diverging" in row["roles"] and "continuous" in row["domains"] for row in rows)
    assert all("source" not in row and "source_url" not in row for row in rows)


def test_palette_search_requires_explicit_rejected_audit_mode() -> None:
    registry = PaletteRegistry()
    production = registry.search(role="qualitative", limit=100)
    audit = registry.search(role="qualitative", include_rejected=True, limit=100)
    assert production
    assert all(row["status"] == "ACCEPT" for row in production)
    assert all(row["status"] == "ACCEPT" for row in audit if row.get("result_kind") != "coverage_gap")
    assert all("source" not in row and "source_url" not in row for row in audit)


def test_palette_search_enforces_coverage_gaps_and_capacity_semantics() -> None:
    registry = PaletteRegistry()
    for request in ("categorical_large", "composition"):
        result = registry.search(coverage=request)
        assert result == [{
            "result_kind": "coverage_gap",
            "status": "COVERAGE_GAP",
            "coverage": request,
            "accepted_candidates": [],
            "source_neutral": True,
            "message": "accepted palette coverage is intentionally unresolved",
        }]
    large = registry.search(role="qualitative", capacity=30, include_rejected=True)
    assert large[0]["status"] == "COVERAGE_GAP"
    assert large[0]["coverage"] == "categorical_large"
    assert registry.search(coverage="categorical_small")[0]["palette_id"] == "okabe_ito"
    assert registry.search(coverage="categorical_medium")[0]["palette_id"] == "paul_tol"
    continuous = registry.search(role="diverging", domain="continuous", capacity=200, limit=20)
    assert continuous
    assert all(row["status"] == "ACCEPT" for row in continuous)
    assert all(row["continuous_resolution"] >= 200 for row in continuous)


def test_palette_contract_covers_capacity_semantics_and_review_surfaces() -> None:
    registry = PaletteRegistry()
    policy = registry.document["policy"]
    assert set(policy["capacity_bands"]) == {"small", "medium", "large"}
    assert set(policy["required_coverage"]) == {
        "categorical_small",
        "categorical_medium",
        "categorical_large",
        "sequential",
        "diverging",
        "heatmap",
        "UMAP",
        "volcano",
        "highlight_muted",
        "composition",
    }
    assert set(policy["validation_dimensions"]) == {
        "colorblind",
        "luminance",
        "semantic_center",
        "saturation",
        "target_surface",
    }
    assert tuple(policy["terminal_statuses"]) == TERMINAL_STATUSES
    assert set(policy["accepted_coverage"]) == set(policy["required_coverage"])
    assert policy["coverage_gaps"] == ["categorical_large", "composition"]
    assert set(policy["capacity_semantics"]) == {"capacity", "qualitative_capacity", "continuous_resolution"}
    assert all(row["review_surfaces"] == policy["required_review_queries"] for row in registry.candidates.values())
    assert all(row["target_surfaces"] for row in registry.candidates.values())
    assert all(isinstance(row["qualitative_capacity"], int) and row["qualitative_capacity"] >= 0 for row in registry.candidates.values())
    assert all(isinstance(row["continuous_resolution"], int) and row["continuous_resolution"] >= 0 for row in registry.candidates.values())
    assert all(row["status"] in TERMINAL_STATUSES for row in registry.candidates.values())
    assert all("pending" not in str(row).casefold() for row in registry.candidates.values())
