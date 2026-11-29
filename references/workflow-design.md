# 通用操作、统计与模板决策

## 现有项目优先

先识别用户是在修改当前界面还是磁盘项目。磁盘检查不能证明界面已保存；界面有未保存修改时，由原实例保存工作副本，再交给脚本。不要为了导出另开实例覆盖用户正在编辑的项目。

将请求整理为目标项目/图形、需要改变的字段、需要保持的数据和分析、验收条件。信息已存在时直接沿用，只询问影响正确性的缺项。图序号随增删变化，执行前用 inspect 检查；名称重复时结合 ID 和当前界面确认。原生文件可读的 sheet 元数据不是完整对象模型；不猜测不透明图形配置中的关联。

已有项目脚本：`python <skill>/scripts/prism_project.py inspect --project <saved.prism> --compact`。默认先用精简列表选择目标，仅需具体分析参数时去掉 `--compact`；不要重复输出全项目元数据。

只导出：`python <skill>/scripts/prism_project.py export --project <saved.prism> --graph-index 1 --output <folder> --compact`。

微调：`python <skill>/scripts/prism_project.py edit --project <saved.prism> --graph-index 1 --title "Response" --y-min 0 --y-max 2 --output <folder> --compact`。执行器仍保存完整 manifest；精简输出不降低校验、退出或错误检查。

外观修改后的离线检查：`python <skill>/scripts/prism_project.py verify --before <saved.prism> --after <edited.prism> --compact --report <new.json>`。非零退出表示失败；检查原有 CSV、表身份、分析参数及结果缓存、图/分析身份和可读 inputDataSets，允许原生保存新增派生条目。列标题和不透明图形/标注关联不在此检查内，仍须核对导出图。该命令不能证明独立重复成立或检验选择正确；原文件未被提前改动还需对照已有 manifest 的源哈希。无需每轮重写 ZIP/哈希比较代码。

两个执行模式均先创建独立磁盘副本，不主动 RecalcAll。export 不保存新源项目；edit 在本次目录另存 edited.prism，核对数据 CSV 与分析参数未改变。支持标题内容、轴标题内容、配色方案和 Y 范围；模板若隐藏标题，修改文字不会自动使标题显示；字体、误差条、标注位置、图形类型继续使用匹配模板或原生界面。PNG/PDF 均需预览；不能把字节级参数检查当作统计结果或画面正确的全部证据。

可选 `--backend ole --script-encoding gb18030 --prism-exe <exe>`，按本机已验证配置使用。脚本目前逐次启动执行器，尚未实现持久会话、模板缓存、批量项目调度。

## 操作路径

替换数据使用 prism_plot.py，保留匹配模板并原生重算。两组 t 检验的方法变更使用 prism_analysis.py，见 [native-statistics.md](native-statistics.md)；保留图形并核对重算结果及全部受影响标注。新数据需要柱状+散点+SEM时，优先使用 `--analysis <method> --style bar-points`，无需重复在界面配置。只有未知设置或缺少匹配模板才进入界面配置。能通过明确控件/菜单设置时优先使用；拖动后检查当前画面。重复失败先确认选中对象、焦点和版本，不盲目重试。日志中的时间是执行阶段时间，不能当作完整人工交互耗时。

## 统计设计与结果

先确定研究问题、独立观测单位、配对/重复测量关系、因素及其水平、批次或嵌套、缺失值和预定比较。列数、文件名、少量样本的正态性检验不能单独决定分析方法。不为获得某个显著性水平切换检验。

记录展示尺度与分析尺度、变换和归一化参照、缺失值处理、单双侧、置信水平、多重比较范围及校正。默认 Mean ± SEM 是已有展示偏好，不是统计方法选择规则；尊重用户指定展示。没有设计信息时不将每个数据点自动认作独立重复。

从 Prism 原生结果核对方法、实际纳入 n、检验统计量/自由度（适用时）、估计差值或效应量及其置信区间（方法提供时）、原始或校正后 p、比较两端。区分总体检验、多重比较、方差检验与拟合结果；不根据结果文件里出现 P value 就宣布全部通过。原生结果只提供界限时保留界限，不编造精确值。

图中星号必须对应指定分析与具体比较，核对括号端点及 Comparisons on Graph 列表。固定文字须记录不随数据更新。已确认的设计与设置写在本次 manifest 或分析说明中，后续仅改外观时复用。

当前自动入口仅包含已登记的两组检验、三组单因素 ANOVA 和有限图形。双因素、重复测量、回归等可通过真实 Prism 界面配置，但没有新增自动参数入口；不能用其他检验替代或声称已自动支持。

## 模板复用与验收

分别描述数据结构、统计方案和外观需求，然后匹配兼容的完整原生模板。不能任意拼接不透明图形配置。记录组数/子列容量、缺测与配对规则、分析参数、误差定义、目标表/图/结果页、验证版本及校验值。

Prism Magic 可选择属性套用到兼容图形；核对是否同时复制了标题、坐标范围、误差条或个别数据点格式。未知版本先用副本验证。变更模板后让 Prism 重算并原生保存，核对输入、结果、标注和导出图，再更新登记信息。

仅改外观：检查改动效果、数据和分析参数未意外变化。换数据：核对值/分组/配对及重算结果。换分析：核对完整统计设置、结果和标注。换模板：再查容量、旧标题、坐标裁切和遗漏数据集。验证过的步骤不无故重复；变化涉及哪些部分就检查哪些部分。

官方参考：
- [Prism scripts](https://www.graphpad.com/guides/prism/latest/user-guide/overview.htm)
- [Prism Magic](https://www.graphpad.com/guides/prism/latest/user-guide/prism_magic_apply_style_from_an_example.htm)
- [Pairwise Comparisons](https://www.graphpad.com/guides/prism/latest/user-guide/simple_pairwise_comparisons.htm)
