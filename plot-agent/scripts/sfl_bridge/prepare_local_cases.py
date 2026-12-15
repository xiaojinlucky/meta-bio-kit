#!/usr/bin/env python3
"""Prepare a user's own local R/Python plotting cases for Scientific Figure Library (SFL).

Supports two folder layouts under `--cases-dir`:
  1. Simple folder layout:
     `<case_name>/` containing a preview image (`.png`/`.jpg`/`.jpeg`/`.webp`),
     at least one plotting script (`.R`/`.r`/`.py`/`.Rmd`/`.qmd`), optional data files,
     and an optional `meta.json` (`title`, `family`, `layout`, `tags`, `rights_status`, `citation`).
  2. Structured layout containing a `resource_card.json`.

All generated records keep `distribution = "local_only"` and `assetKind = "visual_reference"`,
and write SHA-256 data manifests alongside `candidates.json`, `LOCAL_GUIDE.md`, and `LOCAL_SEARCH.md`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
CODE_EXTS = {".r", ".py", ".rmd", ".qmd"}
DATA_EXTS = {".csv", ".tsv", ".txt", ".xlsx", ".xls", ".rds", ".qs", ".h5ad"}

FAMILY_META: dict[str, tuple[str, str, str, str]] = {
    "HMP": ("热图与矩阵", "Heatmap", "基因、通路或样本矩阵与相关性、注释或气泡热图展示", "行×列数值矩阵（表达量、相关系数、Z-score、富集矩阵），常带行列分组注释或气泡编码"),
    "DST": ("分布图", "Distribution", "跨组比较连续变量分布（小提琴图、箱线图、云雨图、山脊图、抖动散点）", "分组列 + 连续数值列（评分、表达量或检验指标，注意样本级与细胞级统计单位）"),
    "SCT": ("散点与相关图", "Scatter", "双连续变量相关性、回归拟合、象限散点与边际分布散点", "两组连续数值列，可选分组配色、点大小或拟合曲线"),
    "LIN": ("折线与面积图", "Line and area", "时间序列、阶段动态变化、剂量反应与参数扫描曲线", "有序横轴（时间、阶段、梯度）+ 连续纵轴，可选分组与误差带"),
    "POL": ("极坐标与环形图", "Polar", "雷达图、玫瑰图、环形柱状图、弦图与环形热图", "周期性、多维指标或环形层级与互作关系表"),
    "BAR": ("柱状与棒棒糖图", "Bar", "离散类别数值对比、分组/堆叠柱图、富集条形图与棒棒糖图", "离散类别列 + 数值列，可选分组、误差棒或正负双向比较"),
    "NET": ("网络与互作图", "Network", "基因共表达、蛋白互作、细胞通讯网络与模块拓扑结构", "节点表 + 边表（source、target、权重/方向/分组）"),
    "FLW": ("流向与桑基图", "Flow", "桑基图、冲积图、配体-受体-通路流向与状态转移", "多级类别映射表（source → intermediate → target + 流量权重）"),
    "HIE": ("层级与进化树图", "Hierarchy", "系统发育树、层次聚类树、环形树注释与矩形/圆堆叠树图", "树结构（Newick/hclust）或父子层级表 + 节点元数据"),
    "COM": ("组成与比例图", "Composition", "细胞类型比例堆叠柱图、马赛克图、华夫图与跨组构成变化", "样本/分组 × 类别比例或计数表（单细胞组成对比需注意样本级统计）"),
    "GEO": ("地理与空间地图", "Geographic", "区域分布地图、空间热点、地理连线与空间组织坐标系", "空间坐标或地理边界 + 区域/位置统计值"),
    "FOR": ("森林与效应区间图", "Forest and interval", "回归/Cox/Meta 效应量与置信区间森林图、区间图", "特征名 + 点估计（OR/HR/Beta/差值）+ 置信区间上下限 + P 值"),
    "TRJ": ("轨迹与状态演进图", "Trajectory", "拟时序轨迹、细胞谱系分支、状态演进与时间线分支图", "拟时序或阶段轴 + 状态节点、分支坐标与表达动态"),
    "CMP": ("成对与差值比较图", "Comparison", "哑铃图、配对前后变化、瀑布图与分组增量对比", "配对前后两列或多组差值表"),
    "DIM": ("降维嵌入图", "Dimensional reduction", "UMAP/t-SNE/PCA 聚类嵌入、密度叠加与基因投射", "二维嵌入坐标（UMAP_1/2 等）+ 类别或连续特征"),
    "GEN": ("基因组轨道与染色体图", "Genomic", "曼哈顿图、基因组区间/拷贝数、环状染色体与变异轨道", "染色体 + 物理坐标 + 统计值或注释轨道"),
    "OTH": ("特殊生物与序列图", "Other", "序列标志（Sequence Logo）及其他专用科研图形", "位置频率矩阵（PFM/PWM）或专用数据结构"),
    "THD": ("三维曲面与点云图", "Three-dimensional", "三维曲面、三维散点与空间点云（需核对静态视角可读性）", "三轴连续坐标（X/Y/Z）或二维网格高度矩阵"),
    "VOL": ("火山图", "Volcano", "差异表达/差异丰度基因筛选（log2 fold change vs -log10 P/FDR）", "特征名 + 效应倍数 + P/FDR 列，可选阈值与重点基因标签"),
    "EVA": ("模型评估曲线图", "Evaluation", "ROC/PR 曲线、校准曲线与多模型预测性能对比", "真实标签与预测概率，或敏感度/特异度网格表"),
    "SET": ("集合交集图", "Set", "多集合交集 UpSet 图与维恩图", "多集合成员列表或二元归属矩阵"),
    "MIX": ("多面板组合图", "Mixed / Multi-panel", "明确需要多面板联动布局的复合图形（仅明确要求组合时使用）", "多组关联表或明确需要联合排版的子图集合"),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_img_mime(path: Path) -> str:
    head = path.read_bytes()[:16]
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return "image/png"


def clean_asset_id(prefix: str, rel: str, idx: int) -> str:
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "-", Path(rel).stem).strip("-").lower()
    stem = stem[:36] if stem else f"item-{idx}"
    return f"{prefix}-{idx:02d}-{stem}"


def extract_dois(obj: Any) -> list[str]:
    text = json.dumps(obj, ensure_ascii=False) if isinstance(obj, (dict, list)) else str(obj or "")
    dois: list[str] = []
    for match in re.findall(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", text):
        cleaned = match.rstrip(".,;)")
        if cleaned not in dois:
            dois.append(cleaned)
    return dois


def infer_packages(code_files: list[Path]) -> list[str]:
    pkgs: set[str] = set()
    for cf in code_files:
        txt = cf.read_text(encoding="utf-8", errors="replace")
        if cf.suffix.lower() == ".py":
            pkgs.update(re.findall(r"^\s*(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)", txt, re.MULTILINE))
        else:
            pkgs.update(re.findall(r"(?:library|require)\(\s*[\"']?([A-Za-z][A-Za-z0-9._]+)", txt))
    return sorted(pkgs)[:20]


def infer_language(code_files: list[Path], fallback: str = "R") -> str:
    suffixes = {f.suffix.lower() for f in code_files}
    if ".py" in suffixes and not (suffixes & {".r", ".rmd"}):
        return "Python"
    if suffixes & {".r", ".rmd"}:
        return "R"
    if ".qmd" in suffixes:
        txt = " ".join(f.read_text(encoding="utf-8", errors="replace")[:500] for f in code_files)
        if "{python}" in txt.lower() and "{r}" not in txt.lower():
            return "Python"
        return "R"
    return fallback


def _pick_simple_files(case_dir: Path) -> tuple[Path | None, list[Path], list[Path], list[Path]]:
    all_files = sorted(p for p in case_dir.rglob("*") if p.is_file() and not p.name.startswith("."))
    imgs = [p for p in all_files if p.suffix.lower() in IMAGE_EXTS]
    codes = [p for p in all_files if p.suffix.lower() in CODE_EXTS]
    datas = [
        p for p in all_files
        if p.suffix.lower() in DATA_EXTS and p.name not in {"meta.json", "resource_card.json"}
    ]
    main_fig: Path | None = None
    if imgs:
        imgs.sort(key=lambda p: (0 if p.stem.lower() in {"main_figure", "preview", "figure"} else 1, p.as_posix()))
        main_fig = imgs[0]
    extra_imgs = [p for p in imgs if p != main_fig]
    return main_fig, extra_imgs, codes, datas


def _load_structured_case(case_dir: Path, card: dict[str, Any], default_rights: str) -> dict[str, Any]:
    rid = str(card.get("resource_id") or case_dir.name).strip()
    fam_code = str(card.get("figure_family_code") or "OTH").strip().upper()
    if fam_code not in FAMILY_META:
        fam_code = "OTH"
    fam_zh, fam_en, fam_app, fam_data = FAMILY_META[fam_code]
    subtype_en = str(card.get("figure_subtype_name") or fam_en).strip()
    vg = card.get("visual_grammar") or {}
    layout_kind = str(
        vg.get("layout_kind")
        or ("single_panel" if card.get("default_single_panel_eligible", True) else "multipanel")
    )

    files = card.get("files") or {}
    main_fig = case_dir / str(files.get("main_figure") or "")
    extra_imgs = [case_dir / ef for ef in (files.get("extra_figures") or []) if (case_dir / ef).is_file()]
    codes = [case_dir / cf for cf in (files.get("code") or []) if (case_dir / cf).is_file()]
    datas = [case_dir / df for df in (files.get("data") or []) if (case_dir / df).is_file()]
    if not main_fig.is_file() or not codes:
        s_main, s_extra, s_codes, s_datas = _pick_simple_files(case_dir)
        main_fig = main_fig if main_fig.is_file() else s_main
        extra_imgs = extra_imgs or s_extra
        codes = codes or s_codes
        datas = datas or s_datas

    runnability = card.get("runnability") or {}
    pkgs = [str(p) for p in (runnability.get("declared_packages") or []) if p] or infer_packages(codes)
    lang = str(card.get("language") or infer_language(codes)).strip()
    aliases = [str(a).strip() for a in (card.get("search_aliases") or []) if str(a).strip()]
    fig_labels = [str(t).strip() for t in (card.get("figure_type_labels") or []) if str(t).strip()]
    fig_types = [str(t).strip() for t in (card.get("figure_types") or []) if str(t).strip()]
    raw_tags = [str(t).strip() for t in (card.get("tags") or []) if str(t).strip()]
    dois = extract_dois(card.get("literature_support") or {})
    rights_status = str(card.get("rights_status") or default_rights).strip()
    rights_note = str(card.get("rights_note") or "Retained in personal local library; non-redistributable.").strip()
    adapt_note = str(card.get("adaptation_note") or "").strip()
    title_en = str(card.get("title") or f"{fam_en} · {subtype_en}").strip()
    zh_label = " / ".join(fig_labels[:2]) if fig_labels else fam_zh
    return {
        "rid": rid,
        "fam_code": fam_code,
        "fam_zh": fam_zh,
        "fam_en": fam_en,
        "fam_app": fam_app,
        "fam_data": fam_data,
        "subtype_en": subtype_en,
        "layout_kind": layout_kind,
        "lang": lang,
        "main_fig": main_fig,
        "extra_imgs": extra_imgs,
        "codes": codes,
        "datas": datas,
        "pkgs": pkgs,
        "aliases": aliases,
        "fig_labels": fig_labels,
        "fig_types": fig_types,
        "raw_tags": raw_tags,
        "dois": dois,
        "rights_status": rights_status,
        "rights_note": rights_note,
        "adapt_note": adapt_note,
        "title_zh": f"{zh_label} ({rid})",
        "title_en": title_en,
        "card_file": case_dir / "resource_card.json",
    }


def _load_simple_case(case_dir: Path, default_rights: str) -> dict[str, Any]:
    meta_path = case_dir / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8-sig")) if meta_path.is_file() else {}
    main_fig, extra_imgs, codes, datas = _pick_simple_files(case_dir)

    fam_code = str(meta.get("family") or meta.get("figure_family_code") or "OTH").strip().upper()
    if fam_code not in FAMILY_META:
        fam_code = "OTH"
    fam_zh, fam_en, fam_app, fam_data = FAMILY_META[fam_code]

    rid = str(meta.get("id") or meta.get("resource_id") or case_dir.name).strip()
    layout_raw = str(meta.get("layout") or "single_panel").strip().lower()
    layout_kind = "multipanel" if layout_raw in {"multipanel", "multi_panel", "multi-panel"} else "single_panel"
    lang = str(meta.get("language") or infer_language(codes)).strip()
    pkgs = [str(p) for p in (meta.get("packages") or []) if str(p).strip()] or infer_packages(codes)
    raw_tags = [str(t).strip() for t in (meta.get("tags") or []) if str(t).strip()]
    aliases = [str(a).strip() for a in (meta.get("aliases") or meta.get("keywords") or []) if str(a).strip()]
    title = str(meta.get("title") or case_dir.name.replace("_", " ").replace("-", " ")).strip()
    title_en = str(meta.get("title_en") or title).strip()
    dois = extract_dois(meta.get("doi") or meta.get("citation") or meta.get("notes") or "")
    rights_status = str(meta.get("rights_status") or default_rights).strip()
    rights_note = str(meta.get("rights_note") or "Personal local case collection; local_only.").strip()
    adapt_note = str(meta.get("notes") or meta.get("adaptation_note") or "").strip()

    return {
        "rid": rid,
        "fam_code": fam_code,
        "fam_zh": fam_zh,
        "fam_en": fam_en,
        "fam_app": fam_app,
        "fam_data": fam_data,
        "subtype_en": str(meta.get("subtype") or fam_en).strip(),
        "layout_kind": layout_kind,
        "lang": lang,
        "main_fig": main_fig,
        "extra_imgs": extra_imgs,
        "codes": codes,
        "datas": datas,
        "pkgs": pkgs,
        "aliases": aliases,
        "fig_labels": [title] if title != fam_zh else [],
        "fig_types": raw_tags[:5],
        "raw_tags": raw_tags,
        "dois": dois,
        "rights_status": rights_status,
        "rights_note": rights_note,
        "adapt_note": adapt_note,
        "title_zh": f"{title} ({rid})" if rid not in title else title,
        "title_en": title_en,
        "card_file": meta_path if meta_path.is_file() else None,
    }


def prepare_cases(
    cases_dir: Path,
    out_dir: Path,
    *,
    source_prefix: str = "localcase",
    default_rights: str = "unknown",
) -> dict[str, Any]:
    """Scan `--cases-dir`, write `candidates.json`, data manifests, and local Markdown indexes."""
    cases_dir = cases_dir.resolve()
    out_dir = out_dir.resolve()
    manifests_dir = out_dir / "data-manifests"
    manifests_dir.mkdir(parents=True, exist_ok=True)

    prefix_slug = re.sub(r"[^a-z0-9-]+", "-", source_prefix.lower()).strip("-") or "localcase"
    case_dirs = sorted(p for p in cases_dir.iterdir() if p.is_dir() and not p.name.startswith("."))

    candidates: list[dict[str, Any]] = []
    index_rows: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    family_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for cdir in case_dirs:
        card_path = cdir / "resource_card.json"
        if card_path.is_file():
            info = _load_structured_case(cdir, json.loads(card_path.read_text(encoding="utf-8-sig")), default_rights)
        else:
            info = _load_simple_case(cdir, default_rights)

        main_fig: Path | None = info["main_fig"]
        codes: list[Path] = info["codes"]
        if main_fig is None or not main_fig.is_file():
            skipped.append({"dir": cdir.name, "reason": "missing preview image (.png/.jpg/.jpeg/.webp)"})
            continue
        if not codes:
            skipped.append({"dir": cdir.name, "reason": "missing plotting script (.R/.py/.Rmd/.qmd)"})
            continue

        rid = info["rid"]
        slug = re.sub(r"[^a-z0-9-]+", "-", rid.lower()).strip("-") or re.sub(r"[^a-z0-9-]+", "-", cdir.name.lower()).strip("-")
        template_id = f"{prefix_slug}-{slug}"
        main_fig_sha = sha256_file(main_fig)
        main_fig_mime = detect_img_mime(main_fig)

        code_entries = [
            {
                "rel": cf.relative_to(cdir).as_posix(),
                "path": str(cf.resolve()),
                "sha256": sha256_file(cf),
                "bytes": cf.stat().st_size,
            }
            for cf in codes
        ]
        data_entries = [
            {
                "rel": df.relative_to(cdir).as_posix(),
                "path": str(df.resolve()),
                "sha256": sha256_file(df),
                "bytes": df.stat().st_size,
            }
            for df in info["datas"]
        ]

        dm_path = manifests_dir / f"{template_id}-data-manifest.json"
        dm_obj = {
            "resourceId": rid,
            "sflTemplateId": template_id,
            "language": info["lang"],
            "layoutKind": info["layout_kind"],
            "declaredPackages": info["pkgs"],
            "rightsStatus": info["rights_status"],
            "literatureDois": info["dois"],
            "mainFigure": {
                "rel": main_fig.relative_to(cdir).as_posix(),
                "sha256": main_fig_sha,
                "bytes": main_fig.stat().st_size,
            },
            "codeFiles": [{"rel": c["rel"], "sha256": c["sha256"], "bytes": c["bytes"]} for c in code_entries],
            "bundledDataFiles": [{"rel": d["rel"], "sha256": d["sha256"], "bytes": d["bytes"]} for d in data_entries],
        }
        dm_path.write_text(json.dumps(dm_obj, ensure_ascii=False, indent=2), encoding="utf-8")

        license_str = f"Local case collection (rights_status={info['rights_status']}; local_only, non-redistributable)"
        rights_obj = {
            "license": license_str,
            "distribution": "local_only",
            "attribution": f"Personal local library ({rid}); {info['rights_note']}"
            + (f"; DOI: {', '.join(info['dois'][:2])}" if info["dois"] else ""),
        }

        main_rel = main_fig.relative_to(cdir).as_posix()
        visual_assets = [
            {
                "assetId": "source-image",
                "sourcePath": str(main_fig.resolve()),
                "visualRole": "source_reference",
                "mediaType": main_fig_mime,
                "origin": {"url": f"local://{prefix_slug}/{cdir.name}/{main_rel}"},
                "rights": rights_obj,
            }
        ]
        for idx_ef, ef in enumerate(info["extra_imgs"], 1):
            ef_rel = ef.relative_to(cdir).as_posix()
            visual_assets.append(
                {
                    "assetId": clean_asset_id("extra-img", ef_rel, idx_ef),
                    "sourcePath": str(ef.resolve()),
                    "visualRole": "source_reference",
                    "mediaType": detect_img_mime(ef),
                    "origin": {"url": f"local://{prefix_slug}/{cdir.name}/{ef_rel}"},
                    "rights": rights_obj,
                }
            )

        reference_assets = []
        used_aids: set[str] = set()
        for idx_c, ce in enumerate(code_entries, 1):
            aid = clean_asset_id("code", ce["rel"], idx_c)
            while aid in used_aids:
                aid += "x"
            used_aids.add(aid)
            reference_assets.append(
                {
                    "assetId": aid,
                    "sourcePath": ce["path"],
                    "mediaType": "text/plain",
                    "origin": {"url": f"local://{prefix_slug}/{cdir.name}/{ce['rel']}"},
                    "rights": rights_obj,
                }
            )
        reference_assets.append(
            {
                "assetId": "data-manifest",
                "sourcePath": str(dm_path),
                "mediaType": "application/json",
                "origin": {"url": f"local://{prefix_slug}/{cdir.name}/data-manifest.json"},
                "rights": rights_obj,
            }
        )
        if info["card_file"] is not None:
            card_rel = info["card_file"].relative_to(cdir).as_posix()
            reference_assets.append(
                {
                    "assetId": "case-metadata",
                    "sourcePath": str(info["card_file"].resolve()),
                    "mediaType": "application/json",
                    "origin": {"url": f"local://{prefix_slug}/{cdir.name}/{card_rel}"},
                    "rights": rights_obj,
                }
            )

        is_multi = info["layout_kind"] == "multipanel"
        tag_candidates = [
            source_prefix,
            rid,
            info["fam_code"],
            info["fam_zh"],
            info["fam_en"],
            info["subtype_en"],
            info["lang"],
            "multipanel" if is_multi else "single_panel",
            *(["多面板"] if is_multi else []),
            *info["fig_labels"],
            *info["fig_types"],
            *info["aliases"][:10],
            *info["raw_tags"][:10],
            *info["pkgs"][:6],
        ]
        tags: list[str] = []
        seen_tags: set[str] = set()
        for t in tag_candidates:
            ts = str(t).strip()
            if not ts or len(ts) > 64:
                continue
            k = ts.lower()
            if k not in seen_tags:
                seen_tags.add(k)
                tags.append(ts)
            if len(tags) >= 35:
                break

        desc_parts = [
            f"本地科研绘图案例 {rid}（{info['fam_zh']} / {info['fam_en']} · {info['subtype_en']}，语言：{info['lang']}，版式：{'多面板 multipanel' if is_multi else '独立单图 single_panel'}）。"
        ]
        if info["pkgs"]:
            desc_parts.append("核心包：" + ", ".join(info["pkgs"][:8]) + "。")
        if info["adapt_note"]:
            desc_parts.append("适配要点：" + info["adapt_note"])
        if info["dois"]:
            desc_parts.append("参考文献 DOI：" + ", ".join(info["dois"][:3]) + "。")
        desc_parts.append(f"版权口径：rights_status={info['rights_status']}（仅限个人本地库 local_only）。")

        candidate = {
            "mode": "create",
            "templateId": template_id,
            "title": info["title_zh"],
            "titleEn": info["title_en"],
            "description": " ".join(desc_parts),
            "application": f"{info['fam_app']}。适合用 {info['lang']} 改编到你的真实数据中。",
            "scientificQuestion": f"如何在 {info['lang']} 中用 {info['fam_en']} 准确呈现当前对比关系与数据结构？",
            "visualProfile": f"版式：{info['layout_kind']}；源码：{', '.join(c['rel'] for c in code_entries)}。",
            "dataProfile": f"{info['fam_data']}。随附数据：{', '.join(d['rel'] for d in data_entries) if data_entries else '无独立数据文件'}。",
            "tags": tags,
            "packages": info["pkgs"],
            "assetKind": "visual_reference",
            "language": info["lang"],
            "plotFamily": info["fam_en"],
            "codeStatus": "none",
            "executionStatus": "not_run",
            "license": license_str,
            "visualAssets": visual_assets,
            "referenceAssets": reference_assets,
            "primaryVisualAssetId": "source-image",
            "provenance": {
                "sourceCollection": source_prefix,
                "originalResourceId": rid,
                "figureFamilyCode": info["fam_code"],
                "figureFamilyName": info["fam_en"],
                "layoutKind": info["layout_kind"],
                "rightsStatus": info["rights_status"],
                "literatureDois": info["dois"],
                "mainFigureSha256": main_fig_sha,
            },
            "validationState": {
                "schema": "figure-library.validation-state.v1",
                "plotExecution": {"status": "not_run", "scope": "unknown"},
                "upstreamWorkflow": {"status": "not_run"},
                "scientificValidation": {"status": "not_assessed"},
            },
        }
        candidates.append(candidate)

        row = {
            "resourceId": rid,
            "templateId": template_id,
            "title": info["title_zh"],
            "familyCode": info["fam_code"],
            "familyName": info["fam_en"],
            "familyZh": info["fam_zh"],
            "language": info["lang"],
            "layoutKind": info["layout_kind"],
            "rightsStatus": info["rights_status"],
            "tags": tags[:10],
        }
        index_rows.append(row)
        family_groups[info["fam_code"]].append(row)

    (out_dir / "candidates.json").write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write LOCAL_GUIDE.md
    guide_lines = [
        "# 本地绘图案例分类总览",
        "",
        f"共整理 {len(candidates)} 个本地可视化参考案例（`local_only`，仅用于个人本地 SFL 检索）。",
        "",
        "| 编码 | 英文图类 (`plotFamily`) | 中文图类 | 数量 | 语言分布 | 代表模板 ID |",
        "|---|---|---|---:|---|---|",
    ]
    for fam_code, rows in sorted(family_groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        fam_zh, fam_en, _, _ = FAMILY_META[fam_code]
        lang_counts = Counter(r["language"] for r in rows)
        lang_str = " / ".join(f"{k}:{v}" for k, v in sorted(lang_counts.items()))
        reps = ", ".join(f"`{r['templateId']}`" for r in rows[:3])
        guide_lines.append(f"| `{fam_code}` | `{fam_en}` | {fam_zh} | {len(rows)} | {lang_str} | {reps} |")
    (out_dir / "LOCAL_GUIDE.md").write_text("\n".join(guide_lines) + "\n", encoding="utf-8")

    # Write LOCAL_SEARCH.md
    search_lines = [
        "# 本地案例检索速查表",
        "",
        "| 模板 ID | 图类 | 语言 | 标题 | 标签 |",
        "|---|---|---|---|---|",
    ]
    for row in index_rows:
        search_lines.append(
            f"| `{row['templateId']}` | `{row['familyCode']}` ({row['familyZh']}) | {row['language']} | {row['title']} | {', '.join(row['tags'][:6])} |"
        )
    (out_dir / "LOCAL_SEARCH.md").write_text("\n".join(search_lines) + "\n", encoding="utf-8")

    summary = {
        "casesDir": str(cases_dir),
        "outDir": str(out_dir),
        "totalCases": len(candidates),
        "skippedCount": len(skipped),
        "skipped": skipped,
        "byFamily": {k: len(v) for k, v in sorted(family_groups.items())},
        "byLanguage": dict(Counter(r["language"] for r in index_rows)),
        "byRightsStatus": dict(Counter(r["rightsStatus"] for r in index_rows)),
        "candidatesFile": str(out_dir / "candidates.json"),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Prepare local R/Python plotting cases for SFL import")
    ap.add_argument("--cases-dir", type=Path, required=True, help="Root folder containing one subfolder per plotting case")
    ap.add_argument("--out-dir", type=Path, required=True, help="Output directory for candidates.json, manifests, and indexes")
    ap.add_argument("--source-prefix", default="localcase", help="Prefix for generated SFL templateId values (default: localcase)")
    ap.add_argument(
        "--default-rights",
        choices=("allowed", "unknown", "restricted"),
        default="unknown",
        help="Fallback rights_status when meta.json/resource_card.json omits it (default: unknown)",
    )
    args = ap.parse_args(argv)
    summary = prepare_cases(
        args.cases_dir,
        args.out_dir,
        source_prefix=args.source_prefix,
        default_rights=args.default_rights,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
