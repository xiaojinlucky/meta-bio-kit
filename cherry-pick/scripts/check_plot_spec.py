#!/usr/bin/env python3
"""Lightweight pre-plot semantic check (stdlib only).

Validates a minimal plot specification JSON BEFORE writing or running plotting
code, blocking cross-level mixing, incompatible units/scales, unbacked custom
composite metrics, defensive main-figure clutter, and ad-hoc ugly fallbacks.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

VALID_BIOLOGICAL_LEVELS = {
    "compartment",
    "cell_subtype",
    "single_gene",
    "gene_program",
    "tf_activity",
    "pathway",
    "cell_communication",
    "sample_clinical",
    "spatial_region",
}

VALID_METRIC_FAMILIES = {
    "proportion",
    "fold_change",
    "expression",
    "percent_positive",
    "enrichment_score",
    "communication_weight",
    "activity_score",
    "hazard_ratio",
    "count",
    "rank",
    "correlation",
    "survival",
    "spatial_metric",
}

VALID_AGGREGATION_UNITS = {
    "single_cell",
    "cell_subtype",
    "sample",
    "patient",
    "spot_region",
    "gene_set",
}

VALID_VISUAL_TIERS = {
    "tier1_reference_panel",
    "tier2_sfl_catalog",
    "tier2_integrated_pkg_viz",
    "tier3_non_quantitative_schematic",
}

VALID_PROVENANCE = {
    "published_method",
    "package_native",
    "reference_paper",
    "standard_stat",
}

INTERNAL_LABEL_PATTERNS = [
    re.compile(r"\b[A-Z]{2,5}\+[A-Z]{2,5}\s+gain\b", re.IGNORECASE),
    re.compile(r"\b(?:raw_v\d+|post[\s_-]?basic|in-sample|preselector|QC_[A-Za-z0-9]+|Step0?\d+[a-z]?|tmp_[A-Za-z0-9]+|is_kept|flag_pass)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:KO|WT|KD|OE)\s*\+\s*(?:[A-Za-z0-9_]+\s+){0,2}(?:expr(?:ession)?|regulon|DEGs?|TFs?|score|filter|only)\b"
        r"|\bexpr(?:ession)?\s*\+\s*(?:regulon|KO|WT|DEGs?|TFs?)\b|\+\s*regulon\b"
        r"|\bMean\s+logCP10K\b|\bDetected\s*\(%\)|\b(?:Pct|Avg)\.?\s+expr(?:essed|ession)?\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:[A-Z]\d+|Stage\s*\d+)\s+[A-Za-z]+\s+source\b", re.IGNORECASE),
]

NON_CNS_AXIS_OR_CANVAS_PATTERNS = [
    (
        "no_errorbar_def_on_axis",
        re.compile(r"\(\s*(?:mean\s*(?:\+/-|±)\s*(?:SE|SEM|SD|s\.e\.m\.|s\.d\.)|median\s*(?:\+/-|±)\s*IQR|95%\s*CI)\s*\)", re.IGNORECASE),
        "误差棒/置信区间定义（mean ± s.e.m. / 95% CI）应写入图外 figure legend，不要塞进坐标轴或 plot legend",
    ),
    (
        "no_sorting_instruction_on_axis",
        re.compile(r"\b(?:ordered|ranked|sorted)\s+by\b", re.IGNORECASE),
        "排序规则（ordered/ranked/sorted by ...）应写入图外 figure legend，不要塞进坐标轴或 plot legend",
    ),
    (
        "no_author_year_on_canvas",
        re.compile(r"\bin\s+[A-Z][a-z]{2,}\s+(?:19|20)\d{2}\b"),
        "外部文献作者年份（如 in Smith 2025）应写入图外 figure legend，不要写进图内主标题或轴标",
    ),
    (
        "no_ascii_math_or_spoiler_on_canvas",
        re.compile(r"\+/-|\blog2FC\b|\bn\.s\.|\be-0[3-9]\b|\((?:[A-Z]\d+|Stage\s*\d+)\s+peak\)", re.IGNORECASE),
        "图面禁出现 ASCII 数学/统计写法（+/-、log2FC、e-05、n.s.）或剧透括号（如 (S2 peak)），请改规范排版符号并去剧透",
    ),
    (
        "no_sample_ratio_parentheses",
        re.compile(r"\(\s*(?:\d+\s*/\s*\d+(?:\s+(?:mice|samples|patients|cohorts|replicates))?|#[0-9]+/\d+)\s*\)", re.IGNORECASE),
        "图面、轴标与图内图例严禁追加样本比例括号（如 (3/3)、(4/4)），请移入图外 figure legend",
    ),
    (
        "no_fraction_percent_unit_conflict",
        re.compile(r"\bFraction\b[^()\n]{0,40}\(%\)", re.IGNORECASE),
        "Fraction（0–1 量纲）与 (%)（0–100% 量纲）冲突，0–100% 占比请统一改写为 Proportion (%)",
    ),
]

DEFENSIVE_LABEL_PATTERNS = [
    re.compile(r"\bAP-1\s+stress\s+control\b", re.IGNORECASE),
    re.compile(r"\bNot\s+evaluated\b", re.IGNORECASE),
]

DEFENSIVE_RAW_ESTIMATE_PATTERN = re.compile(
    r"\b(?:raw(?:\s*(?:ρ|β)|\s+(?:rho|r|or|hr|beta|corr(?:elation)?|estimate))"
    r"|unadj(?:usted|\.)?(?:\s*(?:ρ|β)|\s+(?:rho|r|or|hr|beta|corr(?:elation)?|estimate|model|coef(?:ficient)?))"
    r"|crude(?:\s*(?:ρ|β)|\s+(?:rho|r|or|hr|beta|estimate|model)))\b",
    re.IGNORECASE,
)

DEFENSIVE_ADJUSTED_ESTIMATE_PATTERN = re.compile(
    r"\b(?:partial(?:\s*(?:ρ|β)|\s+(?:rho|r|beta|corr(?:elation)?|estimate))"
    r"|adj(?:usted|\.)?(?:\s*(?:ρ|β)|\s+(?:rho|r|or|hr|beta|corr(?:elation)?|estimate|model|coef(?:ficient)?)))\b",
    re.IGNORECASE,
)

SUITE_CONSISTENCY_KEYS = (
    "palette_id",
    "ci_format",
    "distribution_geom",
    "title_policy",
)

DISALLOWED_PROTOTYPE_PROVENANCE = {
    "model_subjective",
    "stitched_drafts",
    "ad_hoc_blend",
    "unanchored_custom",
}


def _resolve_prototype_anchor(item: dict[str, Any]) -> str:
    explicit = str(item.get("canonical_anchor_id") or "").strip()
    if explicit:
        return explicit
    tier = str(item.get("visual_tier") or "").strip()
    if tier == "tier2_sfl_catalog":
        tpl = str(item.get("template_id") or "").strip()
        if tpl:
            return f"sfl:{tpl}"
    elif tier == "tier2_integrated_pkg_viz":
        pkg = str(item.get("package_name") or "").strip()
        fn = str(item.get("plot_function") or "").strip()
        if pkg and fn:
            return f"pkg:{pkg}::{fn}"
    return ""


def _collect_text_labels(spec: dict[str, Any]) -> list[str]:
    labels: list[str] = []
    for key in ("title", "x_label", "y_label", "color_label", "legend_title"):
        val = spec.get(key)
        if isinstance(val, str) and val.strip():
            labels.append(val.strip())
    for key in ("legend_labels", "row_labels", "column_labels"):
        vals = spec.get(key)
        if isinstance(vals, list):
            for v in vals:
                if isinstance(v, str) and v.strip():
                    labels.append(v.strip())
    for s in spec.get("series") or []:
        if isinstance(s, dict):
            for k in ("label", "metric_name", "axis_label"):
                v = s.get(k)
                if isinstance(v, str) and v.strip():
                    labels.append(v.strip())
    for t in spec.get("tracks") or []:
        if isinstance(t, dict):
            for k in ("label", "metric_name", "axis_label"):
                v = t.get(k)
                if isinstance(v, str) and v.strip():
                    labels.append(v.strip())
    return labels


def _check_channel_group(
    items: list[dict[str, Any]],
    group_name: str,
    blocks: list[dict[str, str]],
) -> None:
    levels = {
        str(it.get("biological_level")).strip()
        for it in items
        if it.get("biological_level")
    }
    units = {
        str(it.get("unit")).strip().lower()
        for it in items
        if it.get("unit")
    }
    families = {
        str(it.get("metric_family")).strip()
        for it in items
        if it.get("metric_family")
    }
    agg_units = {
        str(it.get("aggregation_unit")).strip()
        for it in items
        if it.get("aggregation_unit")
    }

    for lv in sorted(levels):
        if lv not in VALID_BIOLOGICAL_LEVELS:
            blocks.append({
                "rule": "biological_level_vocabulary",
                "detail": f"{group_name} 含未登记生物学层级 '{lv}'，请使用标准枚举：{sorted(VALID_BIOLOGICAL_LEVELS)}",
            })
    if len(levels) > 1:
        blocks.append({
            "rule": "biological_level_consistency",
            "detail": f"{group_name} 混排了不同生物学层级 {sorted(levels)}；请拆分为独立单图或改为独立标度多轨道（multi_track）",
        })

    for mf in sorted(families):
        if mf not in VALID_METRIC_FAMILIES:
            blocks.append({
                "rule": "metric_family_vocabulary",
                "detail": f"{group_name} 含未登记指标品类 '{mf}'",
            })
    if len(units) > 1:
        blocks.append({
            "rule": "unit_and_scale_consistency",
            "detail": f"{group_name} 共用同一坐标轴/色阶但混用了不同单位 {sorted(units)}",
        })
    if len(families) > 1:
        blocks.append({
            "rule": "metric_family_consistency",
            "detail": f"{group_name} 共用同一坐标轴/色阶但混用了不同指标品类 {sorted(families)}",
        })

    for au in sorted(agg_units):
        if au not in VALID_AGGREGATION_UNITS:
            blocks.append({
                "rule": "aggregation_unit_vocabulary",
                "detail": f"{group_name} 含未登记统计汇总单位 '{au}'",
            })
    if len(agg_units) > 1:
        blocks.append({
            "rule": "aggregation_unit_consistency",
            "detail": f"{group_name} 在同一统计对比中混用了不同汇总单位 {sorted(agg_units)}",
        })


def validate_plot_spec(spec: dict[str, Any]) -> dict[str, Any]:
    blocks: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    plot_code = spec.get("plot_code", "<unnamed>")
    is_manuscript = bool(spec.get("is_manuscript_fig", True))
    is_quantitative = bool(spec.get("is_quantitative", True))
    multi_track = bool(spec.get("multi_track", False))

    # 1. Visual provenance (Tier 1 -> Tier 2 SFL or integrated analysis package viz)
    tier = str(spec.get("visual_tier") or "").strip()
    if tier not in VALID_VISUAL_TIERS:
        blocks.append({
            "rule": "tiered_visual_provenance",
            "detail": (
                f"visual_tier='{tier}' 不合规；禁止直接退化为自由自画图。"
                "必须声明为 tier1_reference_panel、tier2_sfl_catalog、tier2_integrated_pkg_viz"
                "（如 SCOP / OmicVerse 等主分析包自带配套可视化）或非定量 tier3_non_quantitative_schematic"
            ),
        })
    elif tier == "tier1_reference_panel":
        if not str(spec.get("reference_code") or "").strip():
            blocks.append({
                "rule": "tier1_reference_missing",
                "detail": "Tier 1 必须填写 reference_code（如 R1-B）",
            })
    elif tier == "tier2_sfl_catalog":
        if not str(spec.get("template_id") or "").strip():
            blocks.append({
                "rule": "tier2_sfl_template_missing",
                "detail": "Tier 2（SFL 图鉴降级）必须填写具体 template_id",
            })
    elif tier == "tier2_integrated_pkg_viz":
        if not (str(spec.get("package_name") or "").strip() and str(spec.get("plot_function") or "").strip()):
            blocks.append({
                "rule": "tier2_pkg_viz_missing",
                "detail": "Tier 2（主分析包配套可视化）必须填写 package_name（如 SCOP / OmicVerse）与 plot_function",
            })
    elif tier == "tier3_non_quantitative_schematic" and is_quantitative:
        blocks.append({
            "rule": "tier3_quantitative_disallowed",
            "detail": "定量数据图禁止使用 tier3_non_quantitative_schematic",
        })

    # 1b. Block subjective or stitched unanchored visual styles
    proto_prov = str(spec.get("prototype_provenance") or "").strip().lower()
    if spec.get("unanchored_stitched_style") or proto_prov in DISALLOWED_PROTOTYPE_PROVENANCE:
        blocks.append({
            "rule": "no_subjective_or_stitched_visual_style",
            "detail": (
                "禁止凭模型主观臆断或盲目拼合多张旧草稿拼凑视觉风格"
                f"（unanchored_stitched_style={bool(spec.get('unanchored_stitched_style'))}, "
                f"prototype_provenance='{proto_prov}'）；"
                "必须锚定单一真实参考文献 Panel 或单一已核验的 SFL 模板并登记原型锚点"
            ),
        })

    # 2. Check biological level, units, scales, provenance
    if is_quantitative:
        if multi_track:
            tracks = spec.get("tracks") or []
            if not isinstance(tracks, list) or len(tracks) < 2:
                blocks.append({
                    "rule": "multi_track_structure",
                    "detail": "multi_track=true 时至少提供 2 条独立轨道（tracks）",
                })
            for idx, tr in enumerate(tracks):
                if not isinstance(tr, dict):
                    continue
                if not tr.get("independent_scale") or not tr.get("independent_legend"):
                    blocks.append({
                        "rule": "multi_track_independent_scale",
                        "detail": f"轨道 #{idx + 1} 必须显式声明 independent_scale=true 与 independent_legend=true，禁止跨轨共用标尺或色阶",
                    })
                tr_items = tr.get("series") if isinstance(tr.get("series"), list) else [tr]
                _check_channel_group(tr_items, f"轨道 #{idx + 1}", blocks)
                for it in tr_items:
                    if isinstance(it, dict):
                        _check_metric_provenance(it, f"轨道 #{idx + 1}", blocks)
        else:
            series = spec.get("series") or []
            if not isinstance(series, list) or not series:
                blocks.append({
                    "rule": "series_required",
                    "detail": "定量图必须提供至少 1 条 series（含 biological_level、metric_family、unit、aggregation_unit、provenance）",
                })
            else:
                # Group by shared channel (y_axis, color_scale, x_axis) + whole-panel biological level check
                all_levels = {
                    str(s.get("biological_level")).strip()
                    for s in series
                    if isinstance(s, dict) and s.get("biological_level")
                }
                if len(all_levels) > 1:
                    blocks.append({
                        "rule": "biological_level_consistency",
                        "detail": f"同一张非多轨道图内混画了不同生物学层级 {sorted(all_levels)}；请拆分为独立单图或改用 multi_track 独立标尺轨道",
                    })

                by_channel: dict[str, list[dict[str, Any]]] = {}
                for s in series:
                    if not isinstance(s, dict):
                        continue
                    ch = str(s.get("channel") or "y_axis").strip()
                    by_channel.setdefault(ch, []).append(s)
                    _check_metric_provenance(s, f"通道 {ch}", blocks)
                for ch, items in by_channel.items():
                    _check_channel_group(items, f"通道 {ch}", blocks)

        if spec.get("forced_0_1_rescaling") or str(spec.get("normalization") or "").lower() in {
            "minmax_heterogeneous",
            "divide_by_max_cross_metric",
        }:
            blocks.append({
                "rule": "no_forced_0_1_heterogeneous_rescaling",
                "detail": "禁止把不同量纲或不同品类的指标各自除以最大值强压到同一 0–1 坐标轴或色阶",
            })

    # 3. Over-defense & main-figure clutter guard
    if is_manuscript:
        if spec.get("single_cell_de_mode") == "forced_pseudobulk_override":
            blocks.append({
                "rule": "no_forced_pseudobulk_overdefense",
                "detail": "单细胞常规差异分析默认以单细胞为基本单位，禁止未经需求强行切换为样本级伪批量过度防御",
            })
        if spec.get("show_within_group_sparse_sample_dots"):
            blocks.append({
                "rule": "no_within_group_sparse_dots",
                "detail": "多分组主图聚焦组间变化，禁止把组内稀疏样本空心点/一致性防御元素硬塞进主图",
            })
        if spec.get("includes_nonsig_exploratory_result"):
            blocks.append({
                "rule": "no_nonsig_exploratory_in_main",
                "detail": "禁止把未达显著的探索性阴性结果直接摆上主图（必要时留源表或附图说明）",
            })

    # 3b. Single-primary-estimate anti-overdefense forest plot guard
    est_candidates = list(_collect_text_labels(spec))
    for item in (spec.get("series") or []) + (spec.get("tracks") or []):
        if isinstance(item, dict):
            for k in ("estimate_type", "metric_name"):
                v = item.get(k)
                if isinstance(v, str) and v.strip():
                    est_candidates.append(v.replace("_", " ").strip())
            if isinstance(item.get("series"), list):
                for sub in item["series"]:
                    if isinstance(sub, dict):
                        for k in ("estimate_type", "metric_name"):
                            v = sub.get(k)
                            if isinstance(v, str) and v.strip():
                                est_candidates.append(v.replace("_", " ").strip())
    raw_hits = [m.group(0) for txt in est_candidates for m in [DEFENSIVE_RAW_ESTIMATE_PATTERN.search(txt)] if m]
    adj_hits = [m.group(0) for txt in est_candidates for m in [DEFENSIVE_ADJUSTED_ESTIMATE_PATTERN.search(txt)] if m]
    if spec.get("dual_raw_adjusted_overlay") or (raw_hits and adj_hits):
        blocks.append({
            "rule": "no_defensive_raw_adjusted_dual_estimate",
            "detail": (
                "同一森林图严禁防御性并列未校正（Raw/Unadjusted/Crude）与校正（Partial/Adjusted）双口径估计量；"
                f"每行只保留单一锁定主估计值，未校正基线留存上游总览图、源表或图外 Figure Legend"
                f"（命中 raw={sorted(set(raw_hits))[:3]}, adjusted={sorted(set(adj_hits))[:3]}）"
            ),
        })

    # 3c. Optional longitudinal suite consistency check (when chart_family + suite_peers are provided)
    chart_family = str(spec.get("chart_family") or "").strip()
    suite_peers = spec.get("suite_peers")
    cur_anchor = _resolve_prototype_anchor(spec)
    if chart_family and isinstance(suite_peers, list) and suite_peers:
        for peer in suite_peers:
            if not isinstance(peer, dict):
                continue
            peer_family = str(peer.get("chart_family") or "").strip()
            if peer_family and peer_family != chart_family:
                continue
            peer_code = str(peer.get("plot_code") or "<peer>")
            peer_anchor = _resolve_prototype_anchor(peer)
            if cur_anchor and peer_anchor and cur_anchor != peer_anchor:
                blocks.append({
                    "rule": "suite_prototype_anchor_consistency",
                    "detail": (
                        f"同课题同图型 '{chart_family}' 混用了不同原型锚点："
                        f"'{cur_anchor}' 与已锁定面板 {peer_code} 的 '{peer_anchor}' 不一致；"
                        "同一图型家族必须锁定唯一真实原型并共用单一辅助绘图函数"
                    ),
                })
            for key in SUITE_CONSISTENCY_KEYS:
                cur_val = spec.get(key)
                peer_val = peer.get(key)
                if cur_val is None or str(cur_val).strip() == "":
                    continue
                if peer_val is None or str(peer_val).strip() == "":
                    continue
                if str(cur_val).strip() != str(peer_val).strip():
                    blocks.append({
                        "rule": "suite_chart_family_consistency",
                        "detail": (
                            f"同课题同图型 '{chart_family}' 纵向不一致：{key}='{cur_val}' "
                            f"与已锁定面板 {peer_code} 的 {key}='{peer_val}' 漂移"
                        ),
                    })

    # 3d. Intra-panel geom consistency (same content across side-by-side facets/series must share one geom)
    facet_geoms = spec.get("facet_geoms")
    if isinstance(facet_geoms, dict):
        fg_vals = [str(v).strip().lower() for v in facet_geoms.values() if v is not None and str(v).strip()]
        if len(set(fg_vals)) > 1:
            blocks.append({
                "rule": "intra_panel_geom_consistency",
                "detail": (
                    f"同一图内分面子图混用了不同分布/几何图型 {facet_geoms}；"
                    "展示相同语义内容时必须统一 geom（例如全部 Boxplot）"
                ),
            })
    elif isinstance(facet_geoms, list):
        fg_vals = [str(v).strip().lower() for v in facet_geoms if v is not None and str(v).strip()]
        if len(set(fg_vals)) > 1:
            blocks.append({
                "rule": "intra_panel_geom_consistency",
                "detail": (
                    f"同一图内分面子图混用了不同分布/几何图型 {fg_vals}；"
                    "展示相同语义内容时必须统一 geom（例如全部 Boxplot）"
                ),
            })
    if is_quantitative and not multi_track:
        geom_groups: dict[tuple[str, str, str], set[str]] = {}
        for s in spec.get("series") or []:
            if not isinstance(s, dict):
                continue
            g = str(s.get("geom") or s.get("distribution_geom") or "").strip().lower()
            if not g:
                continue
            gkey = (
                str(s.get("channel") or "y_axis").strip(),
                str(s.get("metric_family") or "").strip(),
                str(s.get("aggregation_unit") or "").strip(),
            )
            geom_groups.setdefault(gkey, set()).add(g)
        for gkey, gset in geom_groups.items():
            if len(gset) > 1:
                blocks.append({
                    "rule": "intra_panel_geom_consistency",
                    "detail": (
                        f"同一非多轨道图同通道/同指标/同统计单位 {gkey} 混用了不同 geom {sorted(gset)}；"
                        "并排展示相同内容时必须统一为一致图型"
                    ),
                })

    # 3e. Single quantitative metric ranking benchmark: highlight only #1
    sel_mode = str(spec.get("selection_rule") or spec.get("selection_mode") or "").strip().lower()
    if sel_mode in {"single_quantitative_metric", "single_metric_top1"} or spec.get("single_metric_ranking"):
        hl_count = spec.get("highlight_count")
        hl_ranks = spec.get("highlighted_ranks")
        bad_count = False
        if hl_count is not None:
            try:
                bad_count = int(hl_count) > 1
            except (TypeError, ValueError):
                bad_count = True
        bad_ranks = False
        if isinstance(hl_ranks, list):
            try:
                parsed_ranks = [int(r) for r in hl_ranks]
                bad_ranks = len(parsed_ranks) > 1 or any(r != 1 for r in parsed_ranks)
            except (TypeError, ValueError):
                bad_ranks = True
        if bad_count or bad_ranks:
            blocks.append({
                "rule": "single_metric_top1_highlight",
                "detail": (
                    "单量化指标排序基准图仅允许高亮绝对指标第 1 名（#1），"
                    f"禁止额外高亮次优候选（highlight_count={hl_count}, highlighted_ranks={hl_ranks}）"
                ),
            })

    # 4. Label cleanliness (internal shorthand, non-CNS canvas text & defensive control clutter)
    for lbl in _collect_text_labels(spec):
        for pat in INTERNAL_LABEL_PATTERNS:
            if pat.search(lbl):
                blocks.append({
                    "rule": "no_internal_or_shorthand_label",
                    "detail": f"图面文字命中内部缩写、脚本拼接串或后端词：'{lbl}'",
                })
                break
        for rule_id, pat, msg in NON_CNS_AXIS_OR_CANVAS_PATTERNS:
            if pat.search(lbl):
                blocks.append({
                    "rule": rule_id,
                    "detail": f"{msg}（命中：'{lbl}'）",
                })
        if is_manuscript:
            for pat in DEFENSIVE_LABEL_PATTERNS:
                if pat.search(lbl):
                    blocks.append({
                        "rule": "no_defensive_clutter_label",
                        "detail": f"主图命中无关防御性标签：'{lbl}'",
                    })
                    break

    if not spec.get("upstream_logic_node"):
        warnings.append({
            "rule": "traceability_hint",
            "detail": "建议填写 upstream_logic_node（如 node-1），便于追溯所属筛选漏斗节点",
        })

    return {
        "plot_code": plot_code,
        "gate": "BLOCK" if blocks else "PASS",
        "block_count": len(blocks),
        "warning_count": len(warnings),
        "blocks": blocks,
        "warnings": warnings,
    }


def _check_metric_provenance(
    item: dict[str, Any],
    where: str,
    blocks: list[dict[str, str]],
) -> None:
    prov = str(item.get("provenance") or "").strip()
    if prov not in VALID_PROVENANCE:
        blocks.append({
            "rule": "no_unbacked_custom_metric",
            "detail": (
                f"{where} 指标 '{item.get('metric_name') or item.get('label') or '?'}' 的 provenance='{prov}' 不合法；"
                "禁止自造无文献背书的复合指标，必须属于 published_method / package_native / reference_paper / standard_stat"
            ),
        })
    if prov == "published_method" and not str(item.get("citation") or "").strip():
        blocks.append({
            "rule": "published_metric_citation_required",
            "detail": f"{where} 声明为 published_method 时必须注明文献或方法出处（citation）",
        })


EXAMPLE_SPEC = {
    "plot_code": "P2",
    "upstream_logic_node": "node-1-compartment-screen",
    "is_manuscript_fig": True,
    "is_quantitative": True,
    "visual_tier": "tier2_integrated_pkg_viz",
    "package_name": "SCOP",
    "plot_function": "CellStatPlot",
    "title": "Stromal subcluster abundance across stages",
    "x_label": "Disease stage",
    "y_label": "Proportion of stromal cells (%)",
    "series": [
        {
            "label": "Endothelial",
            "metric_name": "cell_proportion",
            "biological_level": "cell_subtype",
            "metric_family": "proportion",
            "unit": "percent",
            "aggregation_unit": "single_cell",
            "channel": "y_axis",
            "provenance": "package_native",
        }
    ],
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pre-plot semantic check for biological level, unit, and visual tier.")
    parser.add_argument("spec_path", nargs="?", help="Path to a plot spec JSON file (single object or list of objects).")
    parser.add_argument("--init-example", metavar="OUT_JSON", help="Write a minimal valid example plot spec JSON.")
    args = parser.parse_args(argv)

    if args.init_example:
        out = Path(args.init_example)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(EXAMPLE_SPEC, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote example plot spec to {out}")
        return 0

    if not args.spec_path:
        parser.error("Provide spec_path or --init-example OUT_JSON.")

    raw = json.loads(Path(args.spec_path).read_text(encoding="utf-8"))
    specs = raw if isinstance(raw, list) else [raw]
    results = [validate_plot_spec(s) for s in specs]
    overall_pass = all(r["gate"] == "PASS" for r in results)
    payload = {
        "overall_gate": "PASS" if overall_pass else "BLOCK",
        "checked": len(results),
        "results": results,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
