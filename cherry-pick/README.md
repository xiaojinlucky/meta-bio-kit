# cherry-pick

这是一个面向生物医学和组学数据分析的 Agent Skill（当前版本 `v3.4.5`）。它把选参考论文、按完整 `Figure A → F` 顺序小步推进、拆分科研脚本、顶刊画图质检，以及**像师兄师姐手把手带读一样的离线双栏 HTML 审阅网页**整合在同一个轻量技能包里。

## 核心特点

- **师兄/师姐带读式审阅页，追求零阅读门槛**：每一张图卡都顺着人的思考顺序来组织——先在图上方用直白的中文交代「分析目的（为什么做这一步）」，再展示图件，紧贴图件正下方默认展开「怎么看这张图（`how_to_read`）」和「名词解释（`term_notes`）」，接着讲清「核心意义与主线作用（`bio_meaning`）」与「下一步」，只把冗长的原始数字明细和方法参数折进按需抽屉。所有面向人看的文案都按 `human-use` 润色，自动排查 6 类 AI 味、英文翻译腔和首次出现却未解释的生信/统计术语，绝不让读者自己去查资料。
- **左栏连续讲清来龙去脉，右栏同步对照完整文献原图**：本机装有 `answer-me-with-html`（`am.mjs`）与 Node.js 时，自动复用它的图纸（默认）/卡片/纸张主题、明暗切换、卡片评论、段落标注和一键汇总回复；没有时自动退回内置纯 Python 单文件页面。左栏用 `图1`、`图2` 顺次串联过程图和正图，顶栏提供「正图目录」和「只看正图 / 查看全部」开关。
- **完整沿用核心文献 `Figure A → F` 的证明顺序**：默认按锁定参考论文的完整步骤推进，不跳过上游推导只抽孤立下游图；只有确实缺少某种数据或实验条件时才明确说明并补充替代证据。
- **画图前后双道硬性检查与双轴一致性**：画图前可用 `check_plot_spec.py` 拦住跨层级混画、异量纲同轴、自造综合打分、未校正与校正双口径森林图同图叠画（`no_defensive_raw_adjusted_dual_estimate`）、同图内并排子图混用 `geom`（`intra_panel_geom_consistency`）、单量化指标排序高亮非 `#1`（`single_metric_top1_highlight`）、同课题同图型纵向漂移（`suite_chart_family_consistency`）、同图型原型锚点不一致（`suite_prototype_anchor_consistency`）以及主观拼合旧草稿视觉风格（`no_subjective_or_stitched_visual_style`）；导出后可用 `lint_figure_pdf.py` 逐 Panel 硬拦截源码和 PDF 中不规范的图内图例（`plot legend`）与轴标文案（脚本拼接串、内部缩写、误差棒/排序/作者年份/样本比例括号、`Fraction (%)` 单位冲突）、`showtext`、图底方法注脚以及多余白边（支持 `pdfCropMargins` 无损裁边）。
- **每次只推 1 个节点（1–3 张图），探索和审图分开**：先小步出初版图并带着看懂确认，再进精修；探索用学生视角，把关另开独立上下文换导师或审稿人视角。

## 目录结构

- `SKILL.md`：总入口、师兄带读与去 AI 味第一铁律、四阶段工作流与两次人工确认节点。
- `references/01-literature-and-roles.md`：两类参考论文分工、整套 `Figure A → F` 承接规则与三角色协作说明。
- `references/02-biocode-and-walkthrough.md`：线性科研脚本写法、耗时计算与画图拆分、合法探索维度与 6 条红线。
- `references/03-plotagent-cell-rules.md`：前后端分离、画图选型优先级、逐 Panel 图内图例与轴标硬检以及 7 项审图清单。
- `references/04-human-use-and-html.md`：师兄带读卡片写法、去 AI 味 6 条与去翻译腔 3 条、输出前自检清单及 `workbench.json` 模板说明。
- `references/reading-layer-spec.md`：页面排版、正图高亮、字号阶梯与浏览器交互检查说明。
- `references/regression-cases.json`：从真实课题常见问题整理出的 28 项固定自动回归用例。
- `scripts/build_workbench.py`：纯 Python 标准库离线 HTML 构建器，支持 `--init`、`--mirror`、带读框渲染、AI 味与未解释术语提醒、防内部路径泄露和内容安全策略（CSP）哈希校验。
- `scripts/check_plot_spec.py`、`scripts/run_regression_checks.py`：画图前语义核对器与全套回归测试脚本。
- `scripts/lint_figure_pdf.py`：轻量 PDF 与绘图代码检查脚本（含逐 Panel `plot legend` / 轴标硬检与 `pdfCropMargins` 无损裁白边）。
- `scripts/check_public_config.py`、`scripts/upgrade_workbench_html.py`、`scripts/verify_reading_layer.py`：内嵌配置脱敏与防滞后检查、旧版工作台原地升级和可选浏览器验收脚本。
- `assets/columns.css`、`assets/columns.js`：离线双栏样式表和左右联动交互脚本。

## 安装与快速开始

将 `cherry-pick/` 目录复制或软链到你的 AI 编程助手技能目录（例如 `~/.agents/skills/cherry-pick`）即可使用，无需配置 API Key 或外部账号。

在对话里提供你的科学问题、4 项数据情况（数据类型、分组方式、每组样本数、总样本数）和本地数据路径，直接说明要按 `cherry-pick` 梳理分析或生成审阅网页即可。

手工测试内置脚本：

```bash
python scripts/build_workbench.py --init ./my_workbench
python scripts/build_workbench.py --config ./my_workbench/workbench.json --out ./my_workbench/review.html
python scripts/check_public_config.py ./my_workbench/review.html
python scripts/lint_figure_pdf.py ./fig1a.pdf --code ./plot_fig1a.R
```

## 依赖与适用边界

- **必需**：Python `3.10+`（核心构建、语义核对与回归测试只依赖标准库）。
- **可选增强**：`Pillow`（`--mirror` 生成小于 `4.8 MiB` 的压缩分享版）、`PyMuPDF` + `pdfCropMargins`（PDF 矢量文字/图例硬检与无损裁白边）、`playwright` + `axe.min.js`（浏览器交互与无障碍验收）。
- **隐私与边界**：不包含密钥、私人路径或外部网络请求，生成的 HTML 单文件断网即可打开；本技能止步于离线 HTML 审阅页，不包含全自动代写论文、Word 稿件导出与合作者加密打包。
