# 22 类几何图型与检索词表

不管是往开源 **Scientific Figure Library（SFL）** 里检索 `openbiox/Bizard`、`FigureYa` 等公开案例，还是整理自己多年的本地绘图脚本，统一按「图形本身的几何表达类型」分类，能避开同一张图被按不同生物学场景重复归档的混乱。这套 22 类编码体系全部采用单图优先原则；只有确实需要多子图联动排版的复合展示才选 `MIX`。

## 1. 22 类几何图型分类总览

| 编码 | 英文类名 (`plotFamily`) | 中文图类 | 典型图型与科学用途 | 对应输入数据结构 |
|---|---|---|---|---|
| `HMP` | `Heatmap` | 热图与矩阵 | 表达矩阵、相关性热图、带注释聚类热图、气泡热图 | 行×列数值矩阵（表达量、相关系数、Z-score 等），可附行列分组条 |
| `DST` | `Distribution` | 分布图 | 小提琴图、箱线图、云雨图、山脊图、分组抖动散点、密度曲线 | 分组类别列 + 连续数值列（样本/细胞指标，注意区分统计层级） |
| `SCT` | `Scatter` | 散点与相关图 | 双变量散点、线性/局部拟合、分象限散点、边际分布散点 | 两组连续数值列，可选分组颜色、点大小或拟合曲线 |
| `LIN` | `Line and area` | 折线与面积图 | 时间序列、剂量反应、参数扫描、累积分布与置信带趋势图 | 有序横轴（时间、阶段、浓度）+ 连续纵轴 + 分组/误差带 |
| `POL` | `Polar` | 极坐标与环形图 | 雷达图、南丁格尔玫瑰图、环形柱状图、弦图、环形热图 | 周期性、多维度评估表，或圆环层级/配体受体互作矩阵 |
| `BAR` | `Bar` | 柱状与棒棒糖图 | 分组/堆叠柱状图、富集排序条形图、双向棒棒糖、计数点图 | 离散类别列 + 数值列，可选分组、误差棒或正负方向编码 |
| `NET` | `Network` | 网络与互作图 | 基因共表达网络、蛋白互作、细胞通讯网络、模块拓扑图 | 节点表 + 边表（`source`、`target`、权重、方向、节点分组） |
| `FLW` | `Flow` | 流向与桑基图 | 桑基图、冲积图、配体-受体-通路流向、队列状态转移图 | 多级类别列（起点 → 中间层 → 终点）+ 流量权重列 |
| `HIE` | `Hierarchy` | 层级与进化树图 | 系统发育树、层次聚类树、环形树外注释、矩形树图、圆堆叠图 | 树结构文件（Newick / `hclust`）或父子层级关系表 |
| `COM` | `Composition` | 组成与比例图 | 细胞亚型比例堆积柱状图、马赛克图、华夫图、金字塔分布图 | 样本/分组 × 类别比例或计数交叉表 |
| `GEO` | `Geographic` | 地理与空间地图 | 空间分布热点、区域地图、流向连线地图、嵌套子区域图 | 空间边界文件或二维组织切片坐标 + 区域/位置测量值 |
| `FOR` | `Forest and interval` | 森林与效应区间图 | 回归/Cox/Meta 效应森林图、区间胶囊图、均值误差区间对比 | 特征名 + 点估计（OR / HR / Beta）+ 置信区间上下限 + P 值 |
| `TRJ` | `Trajectory` | 轨迹与状态演进图 | 拟时序轨迹、细胞谱系分支演进、发散扇形时序图、泳道图 | 拟时序/阶段轴 + 状态节点、分支坐标或随阶段变化的特征表 |
| `CMP` | `Comparison` | 成对与差值比较图 | 哑铃图、配对前后连线散点、阶梯瀑布图、分组差值对比 | 配对前后两列数值，或多组相对差值与增减序列 |
| `DIM` | `Dimensional reduction` | 降维嵌入图 | UMAP / t-SNE / PCA 细胞聚类图、连续得分映射、密度轮廓叠加 | 二维坐标（`UMAP_1` / `UMAP_2`）+ 细胞分类或连续特征 |
| `GEN` | `Genomic` | 基因组轨道与染色体图 | 曼哈顿图、基因组区间/拷贝数、环状染色体、基因外显子结构图 | 染色体 + 起止坐标 + 统计值或特征轨道注释 |
| `OTH` | `Other` | 特殊生物与序列图 | 序列标志（Sequence Logo）、等高线图与其他专用领域图型 | 位置频率矩阵（PFM / PWM）或特定科学结构矩阵 |
| `THD` | `Three-dimensional` | 三维曲面与点云图 | 三维拟合曲面、三维空间散点（使用前须确保静态视角不互相遮挡） | 三轴连续坐标（X / Y / Z）或二维网格高度矩阵 |
| `VOL` | `Volcano` | 火山图 | 差异表达、差异蛋白或差异甲基化特征筛选（效应倍数 vs 显著性） | 基因/特征名 + `log2 fold change` + `P/FDR` 列 + 重点标注清单 |
| `EVA` | `Evaluation` | 模型评估曲线图 | ROC / PR 曲线、校准曲线、多模型性能对比 | 真实二分类/多分类标签 + 模型预测概率，或敏感度/特异度表 |
| `SET` | `Set` | 集合交集图 | 多集合交集 UpSet 图、多组韦恩图（集合超过 3 个优先用 UpSet） | 集合成员列表或二元归属矩阵 |
| `MIX` | `Mixed / Multi-panel` | 多面板组合图 | 主图配边际统计、跨模态联动（仅当任务明确要求组合展示时选用） | 多张关联表或明确约定的子图拼接结构 |

## 2. 常见科研意图 → 检索关键词速查

在接入 SFL（或检索 `Bizard` / 个人案例库）调用 `figure_library_search` 时，推荐按「图型大类 + 中英文常用词」组合检索，并默认限定单面板风格：

| 科研表达需求 | 推荐中英文检索词 | 建议优先大类 |
|---|---|---|
| 基因/通路/样本聚类矩阵与气泡展示 | `heatmap bubble dotplot clustermap 热图 气泡矩阵` | `HMP` |
| 单细胞或样本间连续数值分布对比 | `violin boxplot raincloud ridge jitter 小提琴 箱线 云雨 山脊` | `DST` |
| 差异基因/蛋白筛选结果展示 | `volcano differential expression 火山图 差异表达` | `VOL` |
| 富集通路排序、Top 基因条形与棒棒糖 | `bar enrichment lollipop pathway 富集 柱状图 棒棒糖` | `BAR` |
| 细胞比例变化与多组构成比较 | `composition stacked proportion waffle 比例 堆积 组成` | `COM` |
| Cox 回归、OR/HR 效应量与置信区间 | `forest interval hazard ratio confidence 森林图 置信区间` | `FOR` |
| 配体-受体流向与阶段状态转移 | `sankey alluvial flow pathway 流向 桑基 冲积` | `FLW` |
| 细胞通讯网络与共表达拓扑关系 | `network correlation chord interactome 网络 互作 共表达` | `NET` / `POL` |
| 拟时序发育轨迹与谱系分支动态 | `trajectory pseudotime lineage branch 轨迹 拟时序 谱系` | `TRJ` |
| 配对前后变化、增量排序与瀑布展示 | `dumbbell paired comparison waterfall 哑铃 配对 瀑布` | `CMP` |
| 降维点云分布、密度叠加与基因投射 | `umap tsne pca embedding density 降维 嵌入` | `DIM` |
| 全基因组关联曼哈顿图与序列特征 Logo | `manhattan genomic chromosome sequence logo 曼哈顿 序列` | `GEN` / `OTH` |
| 诊断预测 ROC 曲线与多基因集合重叠 | `roc auc evaluation upset venn 评估曲线 交集` | `EVA` / `SET` |
