# SFL 与 Bizard 生态接入指南

`PlotAgent` 不自己捆绑庞大的第三方图件仓库，而是和开源的 **Scientific Figure Library（SFL）** 搭配：SFL 负责图库存储、版本索引、图例精确预览和授权校验；`PlotAgent` 负责视觉规范、色板管理、PDF 矢量质检和去白边。

仓库里的 `scripts/sfl_bridge/` 提供了 3 个零私人路径的桥接脚本，方便你把上游开源的 **`openbiox/Bizard`**（含基础图形、组学、临床、Hiplot 和 Python 示例在内的上千个公开图例与教程）以及**你自己几年学习整理下来的个人 R/Python 绘图脚本库**批量导入本地 SFL。

## 第一步：安装本地 SFL 与配套运行环境

1. 前往开源项目主页安装 SFL 并绑定你的本地全局库路径：
   - SFL 仓库：[github.com/xuzhougeng/ScientificFigureLibrary](https://github.com/xuzhougeng/ScientificFigureLibrary)
   - 记录下编译后的 SFL MCP 入口文件 `dist/index.js` 路径（后面传给 `--sfl-entry` 或设为环境变量 `SFL_MCP_ENTRY`）。
2. 环境依赖检查：
   - `collect_bizard.py` 和 `prepare_local_cases.py` 仅使用 **Python 3.10+** 标准库。
   - `publish_to_sfl.mjs` 仅使用 **Node.js 18+** 标准库。
   - 如果需要运行 `plotagent.figure_lint` 和 `plotagent.trim_whitespace`，需额外在你的 Python 环境安装 `PyMuPDF`、`PyYAML`，以及可选的 `pdfCropMargins` 和 `Pillow`。

## 第二步：从上游拉取开源 `openbiox/Bizard` 并导入本地 SFL

`collect_bizard.py` 只会从 `https://github.com/openbiox/Bizard` 下载目录索引、预览图和 `.qmd` 教程原文（完全不自动执行教程代码），并生成 SFL 标准候选清单 `bizard-candidates.json`：

```bash
# 1. 拉取公开 Bizard 图例与教程到本地暂存目录（可先加 --max-items 20 试跑）
python scripts/sfl_bridge/collect_bizard.py \
  --out-dir ./sfl-staging/bizard \
  --max-items 20

# 2. 先在隔离临时库里演练导入前 3 条（不会改动你的真实本地库）
node scripts/sfl_bridge/publish_to_sfl.mjs \
  --candidates ./sfl-staging/bizard/bizard-candidates.json \
  --sfl-entry /path/to/ScientificFigureLibrary/dist/index.js \
  --mode preflight \
  --preflight-limit 3

# 3. 演练通过后去掉 --max-items 全量拉取，再写入你的本地 SFL 个人库
python scripts/sfl_bridge/collect_bizard.py --out-dir ./sfl-staging/bizard
node scripts/sfl_bridge/publish_to_sfl.mjs \
  --candidates ./sfl-staging/bizard/bizard-candidates.json \
  --sfl-entry /path/to/ScientificFigureLibrary/dist/index.js \
  --mode publish \
  --operation-prefix bizard-upstream
```

所有导入条目会自动保留上游出处说明、`local_only` 边界与 `not_run` 执行标记，不与公开仓库重分发混淆。

## 第三步：把你个人收集的绘图脚本按 22 类几何体系导入 SFL

如果你平时积累了大量 R / Python 绘图脚本和成图，可以放进一个目录里，每个案例建一个子文件夹，支持两种常见放法：

### 做法 A：极简文件夹（推荐个人收集直接用）

```text
my-figure-cases/
└── bubble-heatmap-01/
    ├── preview.png          # 任意 .png/.jpg/.jpeg/.webp 预览图
    ├── plot.R               # 你的绘图源码（.R / .py / .Rmd / .qmd）
    ├── example_data.tsv     # 可选的示例数据表
    └── meta.json            # 可选元数据（写标题、22 类编码与来源）
```

`meta.json` 只需要填最关键的几个字段：

```json
{
  "title": "分组气泡相关性矩阵热图",
  "family": "HMP",
  "layout": "single_panel",
  "tags": ["bubble", "heatmap", "correlation"],
  "rights_status": "unknown",
  "citation": "10.1000/optional-doi",
  "notes": "适配多组均值与阳性比例的双重编码"
}
```

### 做法 B：结构化 `resource_card.json` 目录

如果目录里已经带有 `resource_card.json`（包含 `figure_family_code`、`files` 路径、参考文献和权限标记），脚本会自动兼容读取原有字段。

### 生成候选清单并导入本地 SFL

```bash
# 1. 扫描你的文件夹，计算 SHA-256、归类并生成 candidates.json 与个人检索索引
python scripts/sfl_bridge/prepare_local_cases.py \
  --cases-dir ./my-figure-cases \
  --out-dir ./sfl-staging/my-cases \
  --source-prefix mylab

# 2. 先隔离演练，确认结构无误后再发布到真实本地库
node scripts/sfl_bridge/publish_to_sfl.mjs \
  --candidates ./sfl-staging/my-cases/candidates.json \
  --sfl-entry /path/to/ScientificFigureLibrary/dist/index.js \
  --mode preflight

node scripts/sfl_bridge/publish_to_sfl.mjs \
  --candidates ./sfl-staging/my-cases/candidates.json \
  --sfl-entry /path/to/ScientificFigureLibrary/dist/index.js \
  --mode publish \
  --operation-prefix personal-cases
```

脚本会在 `./sfl-staging/my-cases/` 下生成本地可用的 `LOCAL_GUIDE.md` 和 `LOCAL_SEARCH.md`，方便你和你的 AI 助手日后精准搜图。

## 第四步：日常作图时的 SFL × PlotAgent 配合顺序

1. **按 22 类关键词检索 SFL**：结合 [22 类几何图型与检索词表](figure-taxonomy-22.md) 调用 `figure_library_search`（比如搜索 `HMP bubble` 或 `Bizard violin`）。
   - **实测 SFL MCP 检索避坑**：查询 `org.scientificfigurelibrary.local`（包含导入的 Bizard `.qmd` 教程，其在索引中标记为 `code=none`）时**禁止传 `codeStatus: "provided"`**（否则会漏掉大量有效条目）。
2. **先开预览图与描述/代码确认，再锁定单一原型**：调用 `figure_library_get_candidate_images` 时**必传 `{resultSetId, candidateIds}`**；调用 `figure_library_describe` 时**必传 `{providerId, exactSelector}`**（或用 `figure_library_preview_exact_headless` 核实图形结构和标签密度）。确认后将**唯一** `template_id` 登记至课题 `SUITE_VISUAL_ANCHOR_REGISTRY.tsv`，同一图型家族共用单一辅助绘图函数；严禁盲目拼合多张旧草稿或同家族混用多套模板。
3. **在项目自己的脚本里改写适配**：只读参考取出来的案例源码，在你的项目目录里另写线性的 R/Python 脚本绑定真实数据，保持图库原件不动；连续顺序色阶按语义分离（如未标准化 `Average expression` 与 `−log₁₀(FDR)` 显著性暖色阶区分）。
4. **导出后必跑硬检查与去白边**：执行 `python -m plotagent.figure_lint --profile journal_final out.pdf plot.R`；如果白边偏宽就执行 `python -m plotagent.trim_whitespace out.pdf --sync-png` 并重跑一次质检，最后打开 PNG/PDF 核对。
