---
name: prism-skill
description: 在Windows中用GraphPad Prism作图、复用模板、重算统计并导出可编辑项目。适用于表格数据、已有Prism图表和批量导出，支持先预检及中断后继续。
---

# prism-skill：Prism绘图与统计

先确定本次是新建图、换数据、改外观、导出，还是继续上次任务。复用用户确认的实验设计、项目及样式，默认使用脚本；[能力表](references/capabilities.md)和[验收记录](docs/validation.md)给出支持范围。

## 选择入口

| 任务 | 命令或做法 |
|---|---|
| 查看已保存项目的表、图和分析 | `python scripts/prism_project.py inspect --project <file> --compact` |
| 沿用项目换数据或导出选定页面 | `python scripts/prism_workflow.py plan --operation <replace/export> --spec <job.json> --compact`，检查后执行对应操作；见[工作流](references/workflows.md) |
| 继续中断的任务 | `python scripts/prism_workflow.py resume --manifest <manifest.json> --compact` |
| 表格数据新建图 | `python scripts/prism_plot.py plot --compact`，按需选已验证分析或图形模板 |
| 标题、配色、数值轴范围与间隔 | `python scripts/prism_project.py edit --compact` |
| 外观修改后的数据与分析核查 | `python scripts/prism_project.py verify --before <source.prism> --after <new.prism> --compact` |
| 已有两组项目切换t检验 | `python scripts/prism_analysis.py --compact`，支持Welch、普通及配对t检验 |
| 查看已导出图的字号、线宽和预览 | `python scripts/prism_review.py --source <PDF/AI/PNG> --preview <new.png>` |

## 执行要点

- 优先使用已验收的完整项目。先核对来源哈希、表图编号和已有分析设置，再替换数据；同名同序列标题可保留局部格式，标签变化后检查斜体与换行。
- 按实验设计记录观察单位、配对或重复测量关系、比较对象和多重比较族。按目的选择SD、SEM或CI。数据按已确认的纳入规则整理，模拟资料保留来源标识。
- 统计分析和渲染由Prism完成。核对原生输入、分析设置与结果；换数据后检查星号、ns和括号的比较对象。固定文字应对应本次结果，并注明其更新方式。
- `plan`检查配置且不打开Prism。`resume`核对输入、相关脚本和运行程序的指纹，以及检查点与实例退出证据；输入或代码变化后新建任务。只导出时使用`export`，保留已有分析。
- 原始文件和既有交付保留。新任务独立输出，原生项目/图和manifest同层，检查点在`_work`。程序已完成但文件交付失败时，优先从manifest接续。
- 界面有未保存内容时，先由原实例保存工作副本，再运行脚本。字体、线宽或特定标注等未覆盖属性沿模板或集中进行一次界面编辑；使用已验证接口处理原生图形配置。
- 原生执行统一经过`prism_plot.execute`。成功、异常、超时和中断都核对本任务实例退出；保留用户原有实例。清理失败或归属不明时，报告记录位置并停止创建实例，见[实例回收规则](references/prism-automation.md#实例归属与退出验收)。
- 查看最终原生PNG/PDF的标签、数据集、裁切及标注。导出状态与目视检查分别记录；检查后再确认交付。

## 节省上下文

本入口每轮读一次，按任务读取下面的参考。已有记录先看简短回执和本次差异，完整数据与日志留在文件中。已保存的结果用离线预览核对。

需要Computer Use时，先读当前电脑控制技能，再参考[界面操作](references/efficient-ui.md)。一次观察后决定一次动作并刷新；截图和控件文本按下一步所需选择。将同一轮界面改动集中在一个任务实例，保存后退出。

## 按需参考

- [workflow-design.md](references/workflow-design.md)：实验设计及任务范围。
- [workflows.md](references/workflows.md)：配置、预检、替换、导出和接续。
- [data-to-figure.md](references/data-to-figure.md)：新数据导入。
- [template-library.md](references/template-library.md)：模板组合和容量；`profiles`列出实际组合。
- [native-statistics.md](references/native-statistics.md)：原生分析、结果页和关联标注。
- [appearance.md](references/appearance.md)：尺寸、局部格式与标注位置。
- [prism-automation.md](references/prism-automation.md)：程序路径、编码、文件占用与运行诊断；`doctor`检查路径。
