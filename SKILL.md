---
name: prism-skill
description: 使用本机 GraphPad Prism 创建或修改图表、复用模板、执行并核对原生统计分析、导出图片和可编辑项目。适用于表格数据作图以及已有 Prism 项目的检查、微调和导出。
---

# prism-skill：Prism 原生操作与分析

支持范围以 [capabilities.md](references/capabilities.md) 为准，验收见 [validation.md](docs/validation.md)。多表换数据、结果子页与串行导出使用 `scripts/prism_workflow.py replace/export/batch --spec <json> --output <folder>`，见 [workflows.md](references/workflows.md)。固定标注声明不等于自动检测证明。

先判断任务是检查已有项目、只导出、修改外观、替换数据、调整分析，还是新建图。根据改动范围选择最短可靠路径；复用已经确认的实验设计、图形和统计设置。

## 按任务选入口

| 任务 | 入口与参考 |
| --- | --- |
| 检查已保存项目 | `scripts/prism_project.py inspect --project <file> --compact`；先看名称、序号、ID，需要具体参数才去掉 compact |
| 已有项目直接导出 | `prism_project.py export --compact`；不主动重算或覆盖源项目 |
| 标题、配色、X/Y 范围及刻度间隔 | `prism_project.py edit --compact`；另存原生项目并检查数据/分析参数保持不变 |
| 替换数据、新建图 | `scripts/prism_plot.py plot --compact`；优先复制用户指定的完整原生项目并重算 |
| 字体、图形类型、误差条、标注位置 | 使用已验证模板或 Prism 界面配置；不得声称 edit 已覆盖这些功能 |
| 已有两组 t 检验改方法 | `scripts/prism_analysis.py --compact`；支持 Welch、普通、配对 t，原生重算并导出结果摘要 |
| 新数据复用柱状图与统计 | `prism_plot.py plot --analysis <method> --style bar-points`；目前限上述三种 t 检验、两组、SEM |
| 其他统计方案 | 先确定设计和比较目的，在 Prism 配置或选择已验证分析，再核对结果及关联标注 |
| 外观修改前后校验 | `prism_project.py verify --before <original.prism> --after <edited.prism> --compact`；检查原有数据、参数、结果缓存及可读绑定，不启动 Prism |
| 已保存图的字号、线宽与小预览 | `scripts/prism_review.py --source <PDF/AI/PNG> --preview <new.png>`；离线检查，详见 appearance.md |

## 默认执行路线

已有喜欢的项目：直接作为完整模板复用；不要再搜模板库或使用 Magic。先从现有 manifest 取源路径/哈希、表/图/结果位置及分析设置，验证对应文件哈希未变后复用；文件变化或信息缺失时才 inspect。此为记录复用，不是自动缓存功能。

同布局换数据、支持的轴参数修改、原生导出和已支持分析，默认全程脚本。只为新增的不支持外观/分析，或必须处理未保存的界面状态时进入 Computer Use；不要为看图或读取已保存结果启动界面。最终离线查看原生导出图。

只换数值且列标题完全一致时保留标题XML中的局部格式；标签变化后不承诺自动保留斜体，需核对。先确认表布局/组映射和分析适用性。固定星号/括号或未知关联状态不能视为可自动复用的结果；换数据后必须核对原生比较及更新标记，必要时才用界面。不能靠原文件名推断检验与误差条。

轴参数示例：`prism_project.py edit --project <file> --y-interval 10 --output <folder> --compact`。同时设置多个支持参数用一次执行。X范围只用于相应数值轴，不把它当作柱状图组间距或物理宽度。

## 减少往返与上下文

- 同一会话读本入口一次，只按当前任务加载一个相关参考段落；不反复读取整个技能、全目录、完整 manifest 或历史记录。沿用已核实的设置，缺什么查什么。
- 已保存状态优先脚本/模板；界面只补缺失能力。先从最终面板尺寸确定字号、线宽、长标签换行与比较标注，再集中修改；不要边导出边猜字号。
- 需要 Computer Use 时，先读当前 computer-use 技能，再按 [efficient-ui.md](references/efficient-ui.md) 选截图或纯控件文本；避免每步同时展示二者。保留“观察→一次动作→刷新”，不能靠省略刷新或盲点多步省 token。
- 只输出本轮差异、状态、产物路径和阻碍；完整校验写入文件。原生导出后查看小尺寸预览，必要时查看局部细节；预览不替代最终原生文件，也不处理 Computer Use 截图。
- 复用已验收的完整项目作为下一轮模板，保留在项目目录；不把用户实验数据、屏幕坐标或本次样本数写进公共技能资产。失败后针对原因恢复，不重复启动相同流程。

已有项目与统计设计按需读 [workflow-design.md](references/workflow-design.md)；数据导入读 [data-to-figure.md](references/data-to-figure.md)。只改外观无需读取导入和全部统计参考。

## 必须保持的约束

- 原始数据和已有交付保留。每次执行使用独立目录；最终源项目、原生导出图及 manifest 放同层，中间文件在 `_work`。只导出任务不制造无必要的源项目副本作为交付。
- 统计由 Prism 执行；外部脚本可整理和核对输入，不能替代原生分析或改写缓存结果。保留模拟数据标识。
- 不根据列数猜测独立/配对/重复测量设计，不根据显著性挑检验。记录分析尺度、比较对象、多重比较及实际 n。仅改外观不改变统计方案。
- 按实验目的选择SD、SEM或CI并显示观测点。旧CLI的SEM默认仅为兼容，不是所有研究的统一建议；核对原生设置，不通过改图注冒充误差条变化。
- 显著性优先关联原生分析，核对比较列表与括号端点。特殊固定文字须依据已核对结果，并说明不自动更新。
- 已保存文件不能代表当前界面的未保存修改。先确认任务目标状态；需要时由原实例保存工作副本。不能另开实例覆盖被占用项目。
- 程序退出属于交付验收。脚本统一经 `prism_plot.execute`，成功、报错、超时均回收本次确认拥有的实例并核对退出；`Close` 只关闭项目，不能当作程序已退出。保留用户原有实例，禁止按进程名批量关闭。界面操作同样记录并清理自己新开的窗口；仅在用户要求留窗时有意保留指定结果窗口。
- 清理失败或实例归属不明时，保留诊断并报告残留，停止继续创建实例；不能宣布全部完成。执行记录中的 `cleanup.status=clean` 及实际退出证据见 [实例回收规则](references/prism-automation.md#实例归属与退出验收)。
- 所有交付图由 Prism 原生导出。查看最终 PNG/PDF，检查标签、裁切、数据集和标注；文件存在或执行成功不足以证明画面正确。
- 只使用本机已验证的接口和参数。原生文件中不透明的图形配置不可任意拼接。新增能力要实测后才标记支持。

## 按需参考

- [template-library.md](references/template-library.md)：已验证分析/图形目录、容量和版本；当前自动输入仅 Column 和单 Y 子列 XY。
- [native-statistics.md](references/native-statistics.md)：原生分析配置、结果页和关联标注。
- [appearance.md](references/appearance.md)：格式修改、标注定位及界面操作经验。
- [prism-automation.md](references/prism-automation.md)：脚本、OLE、中文编码、文件占用与错误诊断。

`doctor` 仅检查路径；`profiles` 列出实际可用组合。`--analysis` 与 `--graph` 仍互斥，`--style` 从已验证的完整分析模板选择外观，不拼接二进制配置。结果摘要目前仅支持上述三种 t 检验；项目检查不承诺解析全部图形关联。持久会话、转换缓存、任意样式组合和任意统计模型尚未实现。遇到不支持的任务按上述原生界面/模板路径完成。
