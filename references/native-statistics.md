# 原生 t 检验、显著性与项目保存

这些步骤已在本机 Prism 10.3.1 中完成实测。界面位置和默认值可能随版本及用户设置变化，按实际控件文字操作，不沿用截图坐标。统计设置必须符合本次数据的设计，示例中的 Welch 双侧检验不是所有数据的固定选择。

## 已有模板时的脚本工作流

匹配项目内已有原生分析及关联显著性标注时，直接用处理器填入新数据，执行 `Open` → `RecalcAll` → `GoTo R N` → `ExportTable` → `GoTo G N` → 原生图形导出 → `Save`。无需界面操作。`--results-index` 与 `--graph-index` 分别选择结果表和图形，不保证二者序号相同；多表项目还需核对 `--table-index`。

检验设计由项目配置确定，`.pzc` 不改变配对、等方差或单双侧。常见方法可通过 `--analysis` 选择已验证的匹配模板；Prism 10 的 JSON 参数维护路径和完整目录见 [template-library.md](template-library.md)。图形默认 Mean ± SEM，不能沿用 SD 项目只改图注。用替换数据后的原生结果表和图内星号一起更新作为重算证据。两样本 Results 可能记住 Estimation Plot 子页，导出检验时显式 `GoTo R 1 V1`；普通 ANOVA 总体结果 V1、多重比较 V2。

## 修改现有分析：可执行入口（Prism 10.6.0 已验证）

`scripts/prism_analysis.py` 对已保存 `.prism` 的工作副本修改两组 t 检验。先用 `prism_project.py inspect` 定位分析与图形。支持原始 Column 单 Y 列、同表恰好两组，源分析及目标方法均限 Welch、普通或配对 t。含单元格排除/注释、派生输入、其他统计模型时停止该自动入口，改走原生界面。

```powershell
python "<skill>/scripts/prism_analysis.py" --project "D:\input.prism" --method paired-t --paired-rows --unit "每行是同一受试者前后测量" --analysis-index 1 --graph-index 1 --output "D:\figures" --backend ole
```

`--method welch-t` 用于独立样本 Welch；`--method student-t --equal-variance` 明确普通 t 的等方差假设；`--method paired-t --paired-rows` 明确逐行配对。`--unit` 记录独立实验单位，不能用一个参数代替核实实验设计。配对单边缺测会报错。三者均设为双侧，其余参数继承源项目并在保存后核对；切换方法的依据必须来自设计，不来自哪个 p 更小。

程序保留原生分析 ID 和图形，执行 RecalcAll，再保存独立 analysis.prism、可复用 template.pzfx、结果文本、results.json 和 PNG/PDF。检查全部原始数据表与数据集元数据、其他分析参数、源文件哈希及所选原生分析状态。不会写入伪造的结果缓存。图形必须包含所选分析的两组输入；这仍不能证明每个文字标注都与该分析关联，最后需检查导出图。

results.json 的 `primary_test` 是主要两组比较，保留原生 t、df、p 值及界限状态；`descriptive_statistics` 带原生列 ID、列名和实际 n；`native_result` 保留差值、置信区间等完整结果。`p_values` 中的方差诊断及配对 Pearson 相关检验分别标明，不得当作组间比较 p 值。差值方向看原生设置和列 ID，不能假定 sample1 永远是第一列。原生警告仍需人工解释。

2026-10-29 的模拟项目已验证三种方法原生重算，以及关联标记随换数据/换方法从 `**` 到 `***`、再到 `ns` 更新。该测试证明软件链路，不支持对实际实验随意改检验。manifest 保持 `exported_preview_pending`，直到实际查看最终图；程序不自动宣称标注位置或全部画面已通过。

## 首次创建两组原始值模板

1. 在 Column 数据表中核对两组原始数值、样本数、列名及缺测。选择数据表，Analyze → Column analyses → t tests (and nonparametric tests)，勾选需要比较的两组。
2. 对明确的独立、参数检验示例，Experimental Design 选择 Unpaired、Yes. Use parametric test；需要 Welch 时选择 Unpaired t test with Welch's correction. Do not assume equal SDs。配对数据不能使用这个配置。
3. Options 核对 One-tailed / Two-tailed、置信水平、差值方向及 p 值显示方式。不要为了改变星号调整检验；不更改用户全局默认值。可选的 Estimation Plot 是 Prism 原生的均值差与置信区间图。
4. 运行后读取 Prism Results，记录检验名称、p 值或原生显示的界限、p value summary、单双侧、t、df、n。不要把 `<0.0001` 报成从 Prism 读到的精确 p 值，也不要把同页的 F 检验 p 值当成 t 检验结果。
5. 从原始数据表 Create New Graph，选择 Column → Individual values → Scatter plot，默认将 Plot 设置为 Mean with SEM；用户明确指定 SD、置信区间或其他汇总方式时按指定值设置。保留全部观测点，均值与 SEM 由 Prism 根据原始数据计算。模板可能默认 Median 或 Mean with SD，必须检查；不要将中位线称作均值线，或把 SD 称作 SEM。新图可避免演示模板的旧统计表和浮动备注进入最终导出。
6. 在该图 Insert → Pairwise Comparisons。双击比较标注打开 Format Pairwise Comparisons，在 Comparisons on Graph 核对选中的 Prism 分析及比较对象，在 Appearance 选择 Asterisks 或 Numeric values 和括号样式。显著性由所选分析自动产生，不手填星号。
7. 在 Prism 中完成标题、Y 单位、坐标范围、误差条及排版后保存完整项目。Save As 可选 `.prism` 或 older format `.pzfx`；保留所有原生配置，不能以独立的数据 XML 重建它们。对 `.pzfx`，现有处理器可完整保留配置、填数据并让 Prism 重算。
8. 使用 Prism 导出 PDF、PNG 等所需格式。处理器的 `--graph-index` 必须对应最终图：新建图或 Estimation Plot 会改变图序号，不默认 G1 就是待交付图。在本次交付文件夹中直接保存一份最终源项目，与未经修改的原生导出图并列；脚本和中间文件放入 `_work`，不要在外层再创建项目副本。

## 验收证据

首次配置模板时，在界面确认 Results 中存在指定检验及结果，最终 Graphs 图存在，并从 Format Pairwise Comparisons 确认标注关联的是该分析和组别。后续使用已验收的模板时，可通过脚本原生导出的结果表、PNG 预览、源项目数据核对和执行日志完成验收，无需每次重新打开界面。核对原始值，检查导出图全部样本、汇总定义、误差条、星号、标题和单位。执行日志与完成标记证明原生导出成功；仅复制已有 PDF、仅写出数据表或只保存图形都不能证明原生检验和完整保存。

清单记录原生检验名称及设置、实际图序号、Prism 结果摘要和原生导出路径。如果没有执行或不能核对某一步，保留证据并说明具体未完成部分，不以外部统计或图片后处理补齐。
