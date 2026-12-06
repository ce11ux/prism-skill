# 显式工作流

[English](workflows.en.md)

把一轮作图写成JSON配置后，可以先检查、再执行；中途停止时，从该轮的manifest继续。`plan`读取项目和数据、核对选择与程序位置，不打开Prism，也不创建运行目录。

```powershell
python scripts/prism_workflow.py plan --spec job.json --operation replace --backend ole --compact
python scripts/prism_workflow.py replace --spec job.json --output output --backend ole --compact
python scripts/prism_workflow.py resume --manifest output/workflow-ID/manifest.json --compact
```

`--compact`返回状态、输出数量、这次调用Prism的次数，以及复用的步骤。完整配置、检查点和执行证据在manifest中。需要查看完整计划时，`plan --report plan.json`写入一份新文件。

## 选择与配置

先用`prism_project.py inspect --project input.prism`查看表/图/分析及完整resultSheets。选择器恰好包含id、title或index之一；同名标题拒绝。原生resultSheets的idx从0开始，配置index及Prism的V编号从1开始，不能把子页数组位置当idx。

相对路径以配置文件所在目录为基准：

```json
{
  "project": "input.prism",
  "tables": [{"table": {"index": 1}, "input": "replacement.csv", "paired": false}],
  "graphs": [{"index": 1}],
  "results": [{"analysis": {"index": 1}, "page": {"index": 1}}],
  "experimental_unit": "synthetic independent observation",
  "annotations": [{"state": "linked"}]
}
```

```powershell
python scripts/prism_workflow.py replace --spec replace.json --output output --backend ole
python scripts/prism_workflow.py export --spec export.json --output output --backend ole
python scripts/prism_workflow.py batch --spec batch.json --output output --backend ole
```

export只需project、graphs/results；batch为`["export-a.json", "export-b.json"]`。首次失败停止，已完成项保留。replace只支持同列名顺序的原始单Y Column，整表覆盖并补空旧行；不同n保留空值，paired声明会拒绝非对称缺测。排除/注释、非空行标题、派生输入及其他布局需回Prism配置。所有选中输出的可读输入必须属于映射表，不自动把不同表当镜像。

results.json按原生结构保留输入、参数和结果。查看P值时，同时核对比较对象、校正方法和比较族；标注使用明确的结果路径。

## 接着完成任务

检查点覆盖准备项目、原生重算、标注、原生导出和交付复制。原生导出先暂存在`_work`，核验后复制到结果目录；文件占用导致交付停止时，可以直接继续复制。导出阶段失败而重算已完成时，继续任务会复用已核验的重算项目。

继续前会核对源项目、数据、配置、相关脚本、Prism程序和执行选项。内容保持一致才复用；输入或代码变化后，用`replace`或`export`创建新任务。已编辑的检查点保留并报告位置。`resume`沿用原任务的程序、编码和后端，允许增大`--timeout`。

运行记录包含任务实例的退出证据。上次退出状态不明时，先核查对应`runtime.json`，确认实例已退出后再继续。同一任务有进程锁，防止两个恢复操作同时写入结果。

新运行记录支持`resume`；升级前生成的记录继续作为历史来源保存。批量导出先预检全部配置、再逐项执行，首次失败即停；恢复使用失败项的manifest。

## 标注

固定JSON对象适配仅完成离线测试，尚未完成跨原生对象结构验收，默认关闭。仅对另行验证过的模板在顶层加入`experimental_fixed_annotations: true`才能使用。首版原生验收覆盖linked关联标注重算（显著到ns），不覆盖此实验适配器。多表映射同样仅完成离线多表测试，原生实测为单表替换。

annotations是人工检查后的声明，程序不能自动证明清单完整。none表示无统计标注，linked表示已确认原生关联但仍需检查图，unknown阻止替换。固定标注逐项配置：

```json
{
  "state": "fixed",
  "file": "graphs/GRAPH-ID/objects/OBJECT-ID.json",
  "text_key": "text",
  "analysis": {"id": "ANALYSIS-ID"},
  "p_pointer": "/content/welchTTestModel/welchTTest/pValue/value",
  "display": "p",
  "comparison": "Control vs Treatment",
  "correction_family": "single prespecified comparison"
}
```

对象和P路径须来自当前项目，示例ID不能直接使用。先原生重算检查VALID及输入，再更新固定对象并原生导出。display=p显示数值；stars使用0.0001/0.001/0.01/0.05四星阈值。不得把原始P当调整P。字符串和单范围富文本支持，混合样式拒绝；对象实际字段为title时显式指定。

四组两对比较需预先声明比较及校正族。两个独立t检验不是交互作用检验，也不自动完成校正。首版不提供通用四组Grouped导入/摘要；可在Prism配置后用export选择相应原生子页。
