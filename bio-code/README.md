# bio-code

这是一个面向生信和科研数据分析的 Agent Skill，用来规范脚本编写、旧代码整理和轻量画图。按照这套规范写出来的代码，从上到下可以直接顺着读完，参数就写在调用附近，耗时的计算步骤和画图步骤严格分开。你不用引入笨重的软件工程框架，就能很快地修改分析口径和重画图表。

## 解决什么问题

- **拆开耗时计算和画图，减少重跑成本**：第一部分按不同的耗时步骤分别写脚本，把完整、未截断的原始对象和统计全表保存成文件；第二部分读取这些文件，提取需要的数据、整理 `plot data` 并保存图片。以后想改筛选展示条件或图片排版，直接重跑画图脚本就行，不用重算上游耗时步骤。
- **代码好读、好改、方便复查**：参考 Stata do-file 的线性命令式写法，简单的读写和表格处理保持在单行里。脚本分段采用 Positron 和 RStudio 都能识别的大纲注释，关键步骤就地打印数据维度和分组计数，方便边跑边查。
- **整理旧长脚本时不改变原结果**：帮你给几百行的老脚本补齐步骤大纲、中文意图注释和分段留白，同时保持原有的统计方法、过滤条件和输出口径不变。
- **默认导出可编辑的科研矢量图**：画布上只保留清晰的科学信息，不把内部变量名或筛选条件印进图里。内置 Matplotlib（`pdf.fonttype = 42`）和 R `cairo_pdf` 的最小矢量导出模板，支持调用 `pdfCropMargins` 自动裁掉多余白边。

## 目录结构

```text
bio-code/
├── README.md                              # 本说明文档
├── SKILL.md                               # 技能主说明、三种工作模式与核心规范
├── references/
│   ├── linear-scripting-guide.md          # 线性脚本写法、两段式拆分与旧脚本整理规范
│   ├── scientific-plot-basics.md          # 科学表达规范、配色方案与 R/Python 矢量图模板
│   └── examples-before-after.md           # R/Seurat 与 Python/Scanpy 合成场景前后对比示例
├── scripts/
│   └── audit_bio_script.py                # 零外部依赖的科研脚本静态检查工具（支持 R/Py/Rmd/qmd/Slurm）
└── tests/
    └── test_audit_bio_script.py           # 静态检查工具单元测试与文本脱敏检查
```

## 安装与快速上手

### 1. 让 AI 编程助手自动安装

可以直接把公开仓库地址发给你的编程或科研助手，让它帮忙安装：

> 请帮我从 `https://github.com/xiaojinlucky/meta-bio-kit` 安装 `bio-code` Skill，安装完成后运行它的自检命令确认可用。

### 2. 用命令行安装或手动复制

如果电脑里装了 Node.js，可以用社区命令行工具一键安装（只有这条安装命令需要 Node.js，技能本身运行时不依赖它）：

```bash
npx skills add xiaojinlucky/meta-bio-kit
```

也可以克隆仓库后，把 `bio-code/` 目录复制或软链到常用 Agent 工具的技能目录下（比如 `~/.agents/skills/bio-code`）。

### 3. 配置要求

- **无需额外配置**：不需要 API Key、账号登录或任何云端服务。

## 使用方法与触发示例

装好之后，在日常对话里直接说明需求就能触发：

- **新写分析流程**：`按 bio-code 风格帮我写一套单细胞分析脚本，把 Harmony 整合、差异基因计算和下游点图拆成独立脚本，再把这些顺序步骤写进同一个 Slurm 提交脚本里。`
- **整理旧长脚本**：`帮我整理这份 400 行的分析脚本，加上 Positron 能识别的步骤大纲和中文参数注释，但不要改动任何过滤阈值和统计逻辑。`
- **重新画图并导出**：`读取我已经跑好的差异基因结果表重新画一张火山图，保留可编辑的 Arial 文字并导出矢量 PDF。`

### 独立运行静态检查工具

你也可以直接对单个分析脚本或整个 `scripts/` 目录运行内置检查工具：

```bash
python bio-code/scripts/audit_bio_script.py ./my_analysis/ --strict
```

## 运行环境与兼容范围

- **必需依赖**：Python `3.10+`。内置检查脚本只使用 Python 标准库，支持 Windows、macOS 和 Linux，不绑定特定 AI 编程工具。
- **适用分析环境**：R（`Seurat`、`ggplot2`）或 Python（`scanpy`、`pandas`、`matplotlib`）。
- **可选工具**：如果希望在导出 PDF 后自动裁掉四周多余白边，可以安装开源命令 `pdfCropMargins`（`pip install pdfCropMargins`）。

## 适用边界、数据隐私与测试

- **能力边界与模块分工**：`bio-code` 专注科研分析代码的写法规范、计算与画图拆分和轻量矢量出图检查。如果你需要选定约 3 篇顶刊作为参考、按步骤看图推进，并生成双栏离线 HTML 审图页面，请配合使用同仓库的 `cherry-pick`。本技能不用于开发大型软件工程框架，也不用于代写论文正文。
- **数据与隐私**：技能完全在本地运行，不含任何密钥或网络请求，不会外传你的研究数据和源码。
- **运行回归测试**：
  ```bash
  python -m unittest discover -s bio-code/tests -v
  ```
