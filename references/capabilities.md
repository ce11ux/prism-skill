# 能力与限制

[English](capabilities.en.md)

这是支持范围的统一入口，实测范围见[验收](../docs/validation.md)。

| 入口 | 支持 | 限制 |
|---|---|---|
| prism_plot | Column及单Y子列XY；CSV/TSV/JSON/XLSX；原生项目和图形导出 | 不是通用Grouped/Survival导入或任意统计引擎 |
| 分析模板 | Welch SEM/SD、普通/配对t、Mann–Whitney、Wilcoxon、三组ANOVA+Tukey；实际组合见profiles | bar-points仅三种t检验SEM；不推断未列组合 |
| prism_analysis | 两列原生分析改为Welch/普通/配对t并生成摘要 | 不支持其他通用方法修改或四组通用摘要 |
| prism_project | 检查磁盘项目；导出；标题、配色、数值轴范围/间隔；数据/参数/缓存保护核查 | 无任意字体、线宽、图型修改，不代表UI未保存状态 |
| prism_workflow replace | 显式多表映射、原始单Y Column、同列名顺序、保留富文本和缺测、清空旧行 | 不自动猜镜像；拒绝排除标记、非空行标题、派生表、Grouped |
| prism_workflow export/batch | ID/精确标题/索引与结果子页选择；明确列表串行；失败即停 | 无模糊匹配或并行Prism |
| prism_workflow plan | 预检文件、列名、表图绑定、结果页、程序与输出位置；精简或完整计划 | 检查配置，不启动Prism |
| prism_workflow resume | 核对指纹与检查点，复用重算或暂存导出，继续交付 | 新检查点记录；输入/相关脚本/运行程序一致，前次实例退出已确认 |
| 固定标注（实验，默认关闭） | 显式对象和P路径，字符串或单一格式富文本，记录比较及校正族；离线测试通过 | 未完成真实对象原生验收；无自动检测；混合样式拒绝 |
| 精度 | Column原生CSV逐值Decimal核验，单独报告PZFX序列化差异 | 不使用全局宽容差；XY仍严格PZFX核验 |
| 平台 | Windows原生执行 | 不承诺macOS/Linux执行或全套测试 |

模板存在、方法修改器支持、结果摘要支持、此次原生复测是四个不同层级。旧CLI的SEM默认仅保持兼容，研究者应按目的选择SD/SEM/CI。P值不代表效应大小，不显著不等于等效。
