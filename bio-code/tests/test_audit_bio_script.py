#!/usr/bin/env python3
"""bio-code 审计脚本回归测试与文档边界守卫。"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = SKILL_ROOT / "scripts" / "audit_bio_script.py"

spec = importlib.util.spec_from_file_location("audit_bio_script", AUDIT_SCRIPT)
assert spec is not None and spec.loader is not None
audit_mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audit_mod
spec.loader.exec_module(audit_mod)


class AuditBioScriptTests(unittest.TestCase):
    def test_clean_split_r_and_python_pass_zero_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "01_integrate.R").write_text(
                "\n".join(
                    [
                        "# 作用：执行批次整合与聚类并落盘完整对象检查点",
                        "# 运行环境：r-sc；输入：demo.rds；输出：01_clustered.rds",
                        "library(Seurat)",
                        "seu <- readRDS('demo.rds')",
                        "print(dim(seu))",
                        "print(table(seu$group))",
                        "seu <- NormalizeData(seu)",
                        "seu <- FindVariableFeatures(seu)",
                        "seu <- ScaleData(seu)",
                        "seu <- RunPCA(seu, npcs = 20)",
                        "seu <- RunHarmony(seu, group.by.vars = 'sample')",
                        "seu <- RunUMAP(seu, reduction = 'harmony', dims = 1:20)",
                        "seu <- FindNeighbors(seu, reduction = 'harmony', dims = 1:20)",
                        "seu <- FindClusters(seu, resolution = 0.4)",
                        "print(table(Idents(seu)))",
                        "saveRDS(seu, '01_clustered.rds')",
                    ]
                ),
                encoding="utf-8",
            )
            (root / "02_markers.R").write_text(
                "\n".join(
                    [
                        "# 作用：基于聚类检查点执行全群差异基因检验并保存全量结果表",
                        "# 运行环境：r-sc；输入：01_clustered.rds；输出：02_markers.tsv",
                        "library(Seurat)",
                        "seu <- readRDS('01_clustered.rds')",
                        "markers <- FindAllMarkers(seu, only.pos = TRUE)",
                        "print(dim(markers))",
                        "print(head(markers, 5))",
                        "write.table(markers, '02_markers.tsv', sep = '\\t', row.names = FALSE)",
                    ]
                ),
                encoding="utf-8",
            )
            (root / "03_plot.R").write_text(
                "\n".join(
                    [
                        "# 作用：读取上游表提取特征准备 plot data 并导出发表级矢量图",
                        "library(ggplot2)",
                        "df <- read.delim('02_markers.tsv')",
                        "p <- ggplot(df, aes(avg_log2FC, gene)) + geom_point()",
                        "ggsave('fig.pdf', p, device = grDevices::cairo_pdf, width = 90, height = 70, units = 'mm')",
                    ]
                ),
                encoding="utf-8",
            )
            (root / "01_embed.py").write_text(
                "\n".join(
                    [
                        "# 作用：计算降维嵌入并落盘完整 AnnData 检查点",
                        "# 运行环境：py-sc；输入：in.h5ad；输出：01_umap.h5ad",
                        "import scanpy as sc",
                        "adata = sc.read_h5ad('in.h5ad')",
                        "print(adata.shape)",
                        "print(adata.obs['group'].value_counts())",
                        "sc.pp.normalize_total(adata, target_sum=1e4)",
                        "sc.pp.log1p(adata)",
                        "sc.pp.highly_variable_genes(adata)",
                        "sc.tl.pca(adata)",
                        "sc.pp.neighbors(adata)",
                        "sc.tl.umap(adata)",
                        "sc.tl.leiden(adata)",
                        "print(adata.obs['leiden'].value_counts())",
                        "adata.write_h5ad('01_umap.h5ad')",
                    ]
                ),
                encoding="utf-8",
            )
            (root / "02_deg.py").write_text(
                "\n".join(
                    [
                        "# 作用：基于聚类检查点运行差异基因检验并保存全量表",
                        "# 运行环境：py-sc；输入：01_umap.h5ad；输出：02_deg.csv",
                        "import scanpy as sc",
                        "adata = sc.read_h5ad('01_umap.h5ad')",
                        "print(adata.shape)",
                        "sc.tl.rank_genes_groups(adata, groupby='group')",
                        "deg = sc.get.rank_genes_groups_df(adata, group='case')",
                        "print(deg.head(5))",
                        "adata.write_h5ad('02_ranked.h5ad')",
                        "deg.to_csv('02_deg.csv', index=False)",
                    ]
                ),
                encoding="utf-8",
            )
            (root / "03_plot.py").write_text(
                "\n".join(
                    [
                        "# 作用：读取差异表准备 plot data 并导出 PDF/PNG",
                        "import pandas as pd",
                        "import matplotlib.pyplot as plt",
                        "plt.rcParams.update({'pdf.fonttype': 42, 'ps.fonttype': 42})",
                        "df = pd.read_csv('02_deg.csv')",
                        "fig, ax = plt.subplots()",
                        "ax.scatter(df['logfoldchanges'], df['pvals_adj'])",
                        "fig.savefig('volcano.pdf', bbox_inches='tight', pad_inches=0.04)",
                    ]
                ),
                encoding="utf-8",
            )
            (root / "run_all.sbatch").write_text(
                "\n".join(
                    [
                        "#!/bin/bash",
                        "#SBATCH --job-name=sc_pipe",
                        "Rscript 01_integrate.R && Rscript 02_markers.R && Rscript 03_plot.R",
                    ]
                ),
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(root)
            self.assertEqual(findings, [])

    def test_multi_rate_limiting_stages_serialized_warned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "serial.R").write_text(
                "# 串联了批次整合与全群差异两个限速阶段\n"
                "seu <- RunHarmony(seu, group.by.vars = 'sample')\n"
                "markers <- FindAllMarkers(seu, only.pos = TRUE)\n",
                encoding="utf-8",
            )
            (root / "serial.py").write_text(
                "# 串联了 UMAP 与差异检验两个限速阶段\n"
                "sc.tl.umap(adata)\n"
                "sc.tl.rank_genes_groups(adata, groupby='group')\n",
                encoding="utf-8",
            )
            (root / "single_stage.R").write_text(
                "# 同属整合降维单阶段内的两个调用不应误报\n"
                "seu <- SCTransform(seu)\n"
                "seu <- RunHarmony(seu, group.by.vars = 'sample')\n",
                encoding="utf-8",
            )
            r_findings = audit_mod.audit_target(root / "serial.R")
            py_findings = audit_mod.audit_target(root / "serial.py")
            single_findings = audit_mod.audit_target(root / "single_stage.R")
            self.assertTrue(any(f.severity == "WARN" and f.rule == "multi_rate_limiting_stages_serialized" for f in r_findings))
            self.assertTrue(any(f.severity == "WARN" and f.rule == "multi_rate_limiting_stages_serialized" for f in py_findings))
            self.assertFalse(any(f.rule == "multi_rate_limiting_stages_serialized" for f in single_findings))

    def test_monolith_without_checkpoint_is_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "monolith.R"
            p.write_text(
                "# 计算和画图混在一起且没有保存检查点\n"
                "library(Seurat)\n"
                "seu <- RunHarmony(seu, group.by.vars = 'sample')\n"
                "p <- DimPlot(seu)\n"
                "ggsave('umap.pdf', p)\n",
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(p)
            rules = {(f.severity, f.rule) for f in findings}
            self.assertIn(("FAIL", "monolith_compute_and_plot_no_checkpoint"), rules)

    def test_monolith_with_checkpoint_is_warn(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mixed.R"
            p.write_text(
                "# 存了检查点但仍与出图混在同一脚本\n"
                "library(Seurat)\n"
                "seu <- RunHarmony(seu, group.by.vars = 'sample')\n"
                "saveRDS(seu, 'seu.rds')\n"
                "ggsave('umap.pdf', DimPlot(seu))\n",
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(p)
            rules = {(f.severity, f.rule) for f in findings}
            self.assertIn(("WARN", "monolith_compute_and_plot_mixed"), rules)

    def test_workspace_wipe_and_inline_install_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad_setup.R"
            p.write_text(
                "# 反例\n"
                "rm(list = ls())\n"
                "install.packages('Seurat')\n",
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(p)
            rules = {(f.severity, f.rule) for f in findings}
            self.assertIn(("FAIL", "workspace_wipe"), rules)
            self.assertIn(("FAIL", "inline_package_install"), rules)

    def test_personal_absolute_path_fails(self) -> None:
        linux_home = "/" + "ho" + "me/alice/project/data.rds"
        win_user = "C:" + "\\Us" + "ers\\bob\\data.csv"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "paths.py"
            p.write_text(
                "# 测试路径\n"
                f"a = '{linux_home}'\n"
                f"b = r'{win_user}'\n",
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(p)
            path_hits = [f for f in findings if f.rule == "personal_absolute_path" and f.severity == "FAIL"]
            self.assertEqual(len(path_hits), 2)

    def test_showtext_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "plot.R"
            p.write_text(
                "# 禁止使用 showtext\n"
                "library(showtext)\n"
                "showtext_auto()\n",
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(p)
            self.assertTrue(any(f.severity == "FAIL" and f.rule == "plot_showtext_forbidden" for f in findings))

    def test_plot_style_warnings_caught(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad_plot.py"
            p.write_text(
                "# 绘图反例\n"
                "import matplotlib.pyplot as plt\n"
                "fig, ax = plt.subplots()\n"
                "ax.imshow([[1, 2], [3, 4]], cmap='jet')\n"
                "fig.text(0.5, 0.01, 'filtered: score >= 0.5, n_cells < 50')\n"
                "fig.savefig('bad.pdf')\n",
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(p)
            rules = {f.rule for f in findings}
            self.assertIn("plot_rainbow_or_jet", rules)
            self.assertIn("plot_canvas_method_footnote", rules)
            self.assertIn("matplotlib_missing_fonttype_42", rules)

    def test_structure_and_style_warnings_caught(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "messy.py"
            lines = ["import pandas as pd", "class Wrapper:", "    pass"]
            lines.append("a = pd.read_csv('in.csv'); b = a.copy()")
            lines.extend([f"x{i} = {i}" for i in range(18)])
            p.write_text("\n".join(lines), encoding="utf-8")
            findings = audit_mod.audit_target(p)
            rules = {f.rule for f in findings}
            self.assertIn("missing_script_header", rules)
            self.assertIn("semicolon_chained_actions", rules)
            self.assertIn("excessive_oop_wrapper", rules)
            self.assertIn("missing_inplace_check", rules)

    def test_rmd_chunks_extracted_with_accurate_line_numbers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "report.Rmd"
            p.write_text(
                "---\ntitle: demo\n---\n\n"
                "普通文本包含 ; 分号与 rainbow(5) 不应报错。\n\n"
                "```{r}\n"
                "library(showtext)\n"
                "```\n",
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(p)
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0].rule, "plot_showtext_forbidden")
            self.assertEqual(findings[0].line, 8)

    def test_fragmented_slurm_jobs_warned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for idx in (1, 2, 3):
                (root / f"job_{idx}.sbatch").write_text(
                    f"#!/bin/bash\n#SBATCH --job-name=s{idx}\nRscript 0{idx}_step.R\n",
                    encoding="utf-8",
                )
            findings = audit_mod.audit_target(root)
            self.assertTrue(any(f.rule == "fragmented_slurm_jobs" for f in findings))

    def test_cli_json_and_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            warn_py = Path(tmp) / "warn_only.py"
            warn_py.write_text(
                "# 缺少 fonttype 42\n"
                "import matplotlib.pyplot as plt\n"
                "fig.savefig('fig.pdf')\n",
                encoding="utf-8",
            )
            res_default = subprocess.run(
                [sys.executable, str(AUDIT_SCRIPT), str(warn_py), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_default.returncode, 0)
            payload = json.loads(res_default.stdout)
            self.assertEqual(payload["warn"], 1)

            res_strict = subprocess.run(
                [sys.executable, str(AUDIT_SCRIPT), str(warn_py), "--strict"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_strict.returncode, 1)

    def test_skill_docs_stay_neutral_and_leak_free(self) -> None:
        forbidden = [
            "jinqc",
            "work-node",
            "PlotAgent",
            "plotagent",
            "SFL",
            "Bizard",
            "SCOP",
            "OmicVerse",
            "张泽民",
            "BIOPIC",
            "r.jina.ai",
            "Target pool",
            "Harmony UMAP shows",
            "生信随笔",
            "RefCode",
        ]
        docs = [
            SKILL_ROOT / "SKILL.md",
            SKILL_ROOT / "README.md",
            *(SKILL_ROOT / "references").glob("*.md"),
        ]
        for doc in docs:
            text = doc.read_text(encoding="utf-8")
            for word in forbidden:
                self.assertNotIn(word, text, f"泄露词 {word} 出现在 {doc}")

    def test_general_scientific_heavy_compute_stages_checked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bulk_de.R").write_text(
                "dds <- DESeq(dds)\nres <- results(dds)\nggsave('volcano.pdf', p)\n",
                encoding="utf-8",
            )
            (root / "ml_tune.py").write_text(
                "search = GridSearchCV(est, grid, cv=5).fit(X, y)\n"
                "plt.savefig('roc.pdf')\n",
                encoding="utf-8",
            )
            (root / "multi_general.R").write_text(
                "dds <- DESeq(dds)\nnet <- blockwiseModules(datExpr)\nsaveRDS(net, 'net.rds')\n",
                encoding="utf-8",
            )
            findings = audit_mod.audit_target(root)
            rules_by_file = {(f.file, f.rule, f.severity) for f in findings}
            self.assertIn(("bulk_de.R", "monolith_compute_and_plot_no_checkpoint", "FAIL"), rules_by_file)
            self.assertIn(("ml_tune.py", "monolith_compute_and_plot_no_checkpoint", "FAIL"), rules_by_file)
            self.assertIn(("multi_general.R", "multi_rate_limiting_stages_serialized", "WARN"), rules_by_file)

    def test_nonstandard_plot_legend_and_axis_text_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad_r = root / "bad_legend.R"
            bad_r.write_text(
                "# 绘图反例：图内图例与坐标轴含脚本拼接、内部缩写、误差棒定义、排序说明与样本比例\n"
                "library(ggplot2)\n"
                "p <- ggplot(df, aes(avg_log2FC, pct)) +\n"
                "  labs(\n"
                "    x = 'Subtypes ordered by score',\n"
                "    y = 'Factor loading (mean +/- SE)',\n"
                "    color = 'Stage 2 tissue source'\n"
                "  ) +\n"
                "  scale_color_manual(labels = c('KO + expr + regulon', 'Positive (3/3)'))\n"
                "ggsave('bad.pdf', p, device = grDevices::cairo_pdf)\n",
                encoding="utf-8",
            )
            bad_py = root / "bad_legend.py"
            bad_py.write_text(
                "# Python 绘图反例：单位冲突与内部缩写图例\n"
                "import matplotlib.pyplot as plt\n"
                "plt.rcParams['pdf.fonttype'] = 42\n"
                "fig, ax = plt.subplots()\n"
                "ax.set_ylabel('Fraction of cells (%)')\n"
                "ax.legend(title='Mean logCP10K')\n"
                "fig.savefig('bad.pdf')\n",
                encoding="utf-8",
            )
            good_r = root / "good_legend.R"
            good_r.write_text(
                "# 规范 CNS 图内图例与合法生物符号不得误报\n"
                "library(ggplot2)\n"
                "p <- ggplot(df, aes(avg_log2FC, pct)) +\n"
                "  labs(y = 'Proportion (%)', color = 'Cell type') +\n"
                "  scale_color_manual(labels = c('CD4+ T cells', 'Average expression', 'Other cells'))\n"
                "ggsave('good.pdf', p, device = grDevices::cairo_pdf)\n",
                encoding="utf-8",
            )
            r_hits = [f for f in audit_mod.audit_target(bad_r) if f.rule == "plot_nonstandard_legend_or_axis_text"]
            py_hits = [f for f in audit_mod.audit_target(bad_py) if f.rule == "plot_nonstandard_legend_or_axis_text"]
            good_hits = audit_mod.audit_target(good_r)
            self.assertGreaterEqual(len(r_hits), 5)
            self.assertTrue(all(f.severity == "FAIL" for f in r_hits))
            self.assertGreaterEqual(len(py_hits), 2)
            self.assertTrue(all(f.severity == "FAIL" for f in py_hits))
            self.assertEqual(good_hits, [])


if __name__ == "__main__":
    unittest.main()
