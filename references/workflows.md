# 显式工作流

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

results.json保留原生输入、参数、结果；它不是通用统计摘要。原始P、调整P、校正方法与族应对照参数和明确路径，不取遇到的第一个P值。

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
