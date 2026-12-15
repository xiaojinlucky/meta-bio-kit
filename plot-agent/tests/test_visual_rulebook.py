from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_rulebook_declares_hard_gates_and_semantic_families() -> None:
    from plotagent.paths import package_data

    rulebook = json.loads(package_data("visual_rulebook.json").read_text(encoding="utf-8"))

    assert rulebook["schema_version"] == "plotagent.visual_rulebook.v1"
    assert rulebook["candidate_policy"]["minimum"] == 1
    assert rulebook["hard_gates"]["legend_data_separation"]["required_fields"] == [
        "data_mark_size",
        "legend_symbol_size",
    ]
    assert rulebook["hard_gates"]["collision"]["repair_order"] == [
        "text_text",
        "text_data",
        "layout",
        "grid_hierarchy",
    ]
    assert set(rulebook["semantic_gates"]) == {"heatmap", "volcano", "composition"}
    assert set(rulebook["before_after_required"]) == {
        "umap",
        "scatter",
        "bubble_dot",
        "heatmap",
        "volcano",
        "violin_box",
        "forest_errorbar",
        "composition",
        "dense_label",
        "complex_multipanel",
    }
    assert rulebook["evidence"]["is_runtime_authority"] is False
    assert rulebook["surface_profiles"] == {
        "cell_final": "journal_final",
        "journal_final": "journal_final",
        "paper": "journal_final",
        "standalone": "journal_final",
        "presentation": "presentation",
    }
    assert rulebook["journal_final"]["min_pt"] == 7
    assert rulebook["journal_final"]["max_pt"] == 12
    assert rulebook["journal_final"]["reference_baseline_pt"] == {"ordinary": 7, "axis": 8}
    assert rulebook["journal_final"]["reference_baseline_is_fixed_acceptance"] is False
    assert rulebook["journal_final"]["role_values_are_fixed_acceptance"] is False
    assert rulebook["journal_final"]["enlarged_85mm_example_pt"] == {
        "ordinary": 9,
        "axis": 10,
        "title": 10,
        "tick": 9,
        "legend": 9,
        "panel": 10,
    }
    paper_fonts = {
        key: rulebook["journal_final"][key]
        for key in ("fontsize", "axis_fontsize", "title_fontsize", "tick_fontsize", "legend_fontsize", "panel_fontsize")
    }
    assert all(rulebook["journal_final"]["min_pt"] <= size <= rulebook["journal_final"]["max_pt"] for size in paper_fonts.values())
    assert rulebook["journal_final"]["single_panel_size_mm"] == {
        "scatter_umap": [85, 65],
        "heatmap": [85, 65],
        "volcano": [85, 65],
        "enrichment": [85, 65],
        "forest": [85, 65],
        "violin": [85, 65],
    }
    assert rulebook["presentation"]["min_pt"] == 14
    assert rulebook["presentation"]["max_pt"] == 20
    assert rulebook["presentation"]["role_min_pt"] == {
        "fontsize": 16,
        "axis_fontsize": 16,
        "title_fontsize": 16,
        "tick_fontsize": 14,
        "legend_fontsize": 14,
        "panel_fontsize": 16,
    }
    assert rulebook["presentation"]["role_values_are_fixed_acceptance"] is False
    assert rulebook["presentation"]["target_size_inputs"] == {
        "width_mm": "target_width_mm",
        "height_mm": "target_height_mm",
        "require_both": True,
    }
    assert rulebook["legend_layout"]["bottom_gap_after_axes_decorations_pt"] == [2, 6]
    assert rulebook["legend_layout"]["bottom_categorical_legend"]["default_layout"] == "single_compact_row"
    assert rulebook["legend_layout"]["bottom_categorical_legend"]["automatic_multiline"] is False
    assert rulebook["legend_layout"]["bottom_categorical_legend"]["explicit_multiline_style_key"] == "legend_ncol"
    assert rulebook["legend_layout"]["bottom_categorical_legend"]["title_style_key"] == "legend_title"
    assert rulebook["legend_layout"]["bottom_categorical_legend"]["label_map_style_key"] == "legend_label_map"
    assert rulebook["legend_layout"]["heatmap_colorbar"]["target"] == "top_or_center"
    assert rulebook["long_label_layout"]["truncate"] is False
    assert rulebook["long_label_layout"]["drop"] is False
    assert rulebook["qc_encoding"]["automatic_shape_from_cell_count"] is False
    assert rulebook["in_figure_text"]["allow_processing_log_or_explanation"] is False
    assert rulebook["candidate_policy"]["comparison_requires_reference_image_readback"] is True
    assert rulebook["candidate_policy"]["metadata_score_role"] == "compatibility_only"
    assert rulebook["candidate_policy"]["ready_requires_final_selected_count_match_target"] is True
    assert "working_master_canvas_in" not in rulebook
    assert rulebook["journal_final"]["single_visual_version"] is True



