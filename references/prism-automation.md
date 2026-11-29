# 输入、模板和官方脚本

## 输入约定

CSV/TSV 的第一行为非空且唯一的表头，后续为数值或空值。JSON 采用 `{"columns": ["Control", "Treatment"], "rows": [[1, 2], [3, null]]}`；不接受对象数组以免列顺序不确定。文本文件自动尝试 UTF-8 BOM、UTF-16 BOM、UTF-8、GB18030。

XLSX 第一行为表头，通过 `--sheet` 指定工作表。不指定时仅在只有一张非空工作表时自动选中。公式单元格必须有缓存数值；没有缓存时明确报错，先用 Excel 重新计算并保存。日期、百分比文字和带单位字符串需要先明确转换，不自动猜测。

Column 表每个 YColumn 有一个 Subcolumn；XY 表同时有数值 XColumn。重复 Y 子列、均值/误差子列、Grouped、Survival 和 Multiple variables 不属于处理器支持的输入布局。用户需要这些类型时，扩展明确的转换规则或使用匹配模板和专用导入流程，不强行转换为 column。

## 模板使用

模板的每条曲线、每组的图形绑定、配色、点大小、字体、误差条方式和统计分析由 Prism 文件决定。原始值的汇总默认 Mean ± SEM，用户指定其他方式时遵从；调用处理器前确认模板符合所需汇总方式，不能假设它会将已有 SD 自动切换为 SEM。修改 `.pzfx` 时保留所有其他节点，尤其 `<Template>` 中的不透明配置。处理器仅替换目标表中的数据值和标题，剩余 Y 列清空；模板可画的数据集上限不随输入扩展。

本机内置模板是候选起点，不保证任意安装版本的表格数量和结构一致。运行 `inspect-template` 或将 `.pzt` 由 Prism 保存为 `.pzfx` 后检查；演示模板可能有固定范围、注释或多个图，需要实际预览。项目原有统计设置也会重算，不把继承的统计结果当成用户请求的科学结论。

## 脚本机制

便捷入口 `--analysis welch-t [--error-bars sem|sd]` 由 Python 从 `assets/analysis-profiles.json` 选择已验收模板，默认 SEM，自动绑定表与图序号并检查组数、样本数、模板校验值及原生双侧检验参数。`profiles` 列出可用组合。`.pzc` 本身仍不选择统计方法。官方 [Overview of Prism scripts](https://www.graphpad.com/guides/prism/latest/user-guide/overview.htm) 明确说明分析细节保存在项目文件中；[脚本命令列表](https://www.graphpad.com/support/faq/list-of-all-script-commands-for-graphpad-prism/) 也没有任意设置检验或误差线的命令。

处理器以无 BOM 的 UTF-8 和 CRLF 写出 `.pzc`。Prism 10.3.1 会把 UTF-8 BOM 当作第一条命令的字符，导致 `Unknown Command`。命令行使用 `prism.exe @"full-path.pzc"`（Python 的参数列表由 Windows 自动引用）。模板转换和绘图导出分别使用唯一的完成文件；在读取输出前同时检查完成标记与预期文件。不能只等待 exe 进程退出：启动器可能把脚本转交给已有实例。

核心脚本示例：

```text
CreateLog
Open "D:\run\_work\prepared.pzfx"
RecalcAll
GoTo G 1
SetGraphTitle "实验结果"
SetAxisTitle Y "响应值"
ExportPDF "D:\run\data.pdf" RGB
ExportPNG "D:\run\data.png" 300
Save "D:\run\_work\verification.pzfx"
Save "D:\run\data.prism"
Close
OpenOutput "D:\run\_work\finished.txt"
WText "done"
CloseOutput
```

需要结果表时，在选择图形前插入 `GoTo R <结果表序号>` 和 `ExportTable "D:\run\statistics.txt"`。`.txt` 为制表符文本，`.csv` 为逗号分隔文本。`RecalcAll` 重算项目已有分析，不能创建新的统计设置。处理器先更新完整模板的 XML 数据，再启动 Prism 执行这些命令；Python 不计算统计检验或绘制导出图。

Prism 10.3.1 已实测 `Save` 可生成真正的 `.prism` 文件，`Open` 也可读取该格式。先在 `_work` 保存用于核对 XML 数据的 `verification.pzfx`，再直接保存唯一的 `.prism` 交付源项目；旧版用 `--project-format pzfx`，直接保存并核对最终 `.pzfx`，不另存核对副本。`.prism` 是含数据、原生分析与图形的 ZIP 容器，不能仅重命名 XML。每次运行创建独立文件夹，图形、结果表、清单和源项目放在同一层；运行目录外不额外复制项目。

百分号用于 Prism 脚本变量，标题和路径中的字面 `%` 需写成 `%%`；引号及换行被拒绝，避免破坏脚本。部分旧版本可能不能读取中文 UTF-8 脚本；根据真实错误改用其支持的编码或手动运行，勿直接宣称兼容。导出 SVG 应核对已安装 Prism 的支持情况。

## 保存失败与跨实例占用（Prism 10.6 本机验证）

2026-10-26 使用临时副本做了对照：

| 条件 | 命令 | 结果 |
| --- | --- | --- |
| 目标没有被另一实例占用 | `Open copy.prism` → `Save "copy.prism"` | 成功 |
| 同上 | `Open copy.prism` → `Save` | 成功 |
| 读取界面中打开的项目，另存新路径 | `Open source.prism` → `Save "new.prism"` | 成功 |
| 临时副本被只读共享句柄占用，禁止写入 | `Open copy.prism` → `Save "copy.prism"` | 保存失败 |
| 同上 | `Open copy.prism` → `Save` | 保存失败 |

当时 Windows Restart Manager 查询到源项目由界面的 Prism 进程持有，导出脚本通过 OLE 另建了进程。根因是跨实例写入占用目标，不是显式同名 Save 本身不合法。不要把“换成不带路径 Save”当作解除占用的方法；也不能据这一次故障把所有保存失败都归为占用。

处理顺序：

1. 查看 `.log` 中实际失败的命令，区分读取、导出、保存和完成标记四个阶段。图片已导出不代表后续项目保存成功。
2. 核对是否存在多个 Prism 实例、目标是否仍在另一实例打开。必要时用 Windows Restart Manager 的只读资源查询识别持有者；不要通过终止所有 Prism 进程解除占用。
3. 已在界面完成修改的项目由原实例保存。另一个实例仅导出时可以读取该已保存文件，不再覆盖它；若进行了重算等变更，则原生另存本次运行内的新文件。正常批量流程始终使用独立运行目录中的新目标路径。
4. 需要关闭项目时，只关闭本任务明确拥有且已保存的工作副本；不关闭用户其他项目。完成后校验 ZIP、原生数据/图形/分析、导出签名及实际图片。

原生错误可能留下隐藏的错误对话框，使 OLE 调用一直不退出。执行器读取**本次新写的日志**，发现“保存失败”等明确错误就立即报告，而不是等满默认 120 秒；随后回收确认归属的本次实例，保留日志、所有权和清理记录。每次使用新的完成标记路径，旧标记不能作为本次成功证据。没有匹配的明确错误时仍保留超时机制。清理规则如下。

中文路径被误读属于另一类错误。本机该中文 Prism 10.6 会话已验证 GB18030 脚本可正确打开和保存中文路径；用 `--script-encoding gb18030`（内部 `write_script(..., encoding="gb18030")`），无 BOM、CRLF。默认 UTF-8 不变，先根据日志确认编码问题，不自动切换编码重跑含写入的脚本。脚本编码与日志编码不一定相同：本次脚本为 GB18030，日志为 UTF-8，读取日志须按实际 BOM/解码结果处理。

## 实例归属与退出验收

### 导出目标与新鲜度

每轮导出使用全新目录、完成标记和此前不存在的输出文件。2026-11-26 本机出现保存项目已改变、重复向原路径导出却仍得到旧图的情况；换到不存在的目标后恢复。此为本机故障经验，不推断所有版本都不覆盖。`prism_project.py export/edit` 已使用唯一运行目录；手写原生脚本也应遵守。不要删除或覆盖用户旧交付来解除冲突。

日志成功、时间戳或 marker 只证明部分流程；新产物还须核对图像/PDF的目标改动。若预期画面改变而旧/新导出哈希完全相同，先查保存状态、图序号和输出路径，不重做统计或反复启动。图像 hash 改变也不单独证明视觉修改正确。本机界面线宽值与 PDF 实际笔画值有离散差异，按最终导出检查，不把某次换算关系硬编码成通用规则。

`Close` 只关闭当前项目；完成标记只证明脚本到达指定位置。这两者都不证明 Prism 进程已退出。任务的收尾包括产物验证和实例退出验证。

自动脚本必须走 `prism_plot.execute`（绘图、项目编辑/导出、分析修改共用）。它调用 `prism_runtime.py` 和 `prism_ole.ps1`，默认执行结束即回收临时实例：

1. OLE 在创建对象前记录已有 PID，使用新的 `Prism.command` 对象；仅当能确认唯一新增、路径匹配的 `/Automation` 实例时才执行脚本。记录 PID、精确启动时间、可执行文件路径及启动参数。不使用用户已有的活动对象；归属不明时不发送脚本或 Quit。
2. 正常完成后按官方流程调用该对象的 `Quit()`，释放 COM 对象，再等待并检查原生进程退出。不要沿用旧的“永不调用 Quit”注释；限制应是不能退出未确认归属的实例。
3. 报错、超时或中断走清理路径。先给正常退出机会；仍卡住时，只能回收已确认身份的本次进程。核对路径和启动时间，并持有同一个内核进程句柄后才终止，防止 PID 被重用。用户运行前已有的实例不进入回收名单。
4. CLI 只管理本次直接启动的进程；如果启动器转交给已有实例，不推断接收方或其他同名进程属于自己，也不向它们发送全局 Exit/Quit。
5. 运行串行化；清理未完成的持久记录会阻止新一轮启动。先处理残留再重试，不能因错误连续创建更多实例。清理失败应报告具体 PID/记录路径；不能将失败记录改成 clean 或直接删掉保护记录后继续启动。

`<script>.owner.json` 记录实例归属，`<script>.runtime.json` 记录退出结果、是否需要强制回收，`<script>.launcher.log` 保留执行器诊断。成功返回值的 `cleanup` 会进入各入口的 manifest；失败也保留 runtime 文件。临时目录的 `codex-prism-native.active.json` 是未完成清理的指针；中断后据此定位本次记录，确认归属并清理完成后才能解除阻止。不要把旧的用户实例当作残留。

界面操作也适用相同归属原则：开始时记录已有窗口，自己新开的窗口在工作副本保存并核对后退出；有未保存内容或归属变化时先核实。不要仅凭窗口标题或进程名强制关闭。用户明确要求查看最终可编辑项目时，可有意打开并保留指定的一个结果窗口，在交付说明中写明；调试用实例仍应清理。

2026-10-29 已在两个用户 Prism 进程保留运行的条件下验证：正常完成退出、原生错误卡住回收，以及日志被独占锁住导致真实超时后的回收，均恢复到原进程清单。该结论限本机 10.6.0.890；启动阶段无法确认归属或系统拒绝清理时，会明确失败并阻止继续启动，不能承诺所有异常都能无条件关闭。

## 官方依据

- [Prism scripts overview](https://www.graphpad.com/guides/prism/latest/user-guide/overview.htm)：脚本自动化以现成项目和模板为基础。
- [Windows launching](https://www.graphpad.com/guides/prism/latest/user-guide/launching_a_prism_script_from_outside_prism_%28windows%29.htm)：命令行与 `Prism.command` OLE 入口。
- [Opening and saving Prism files](https://www.graphpad.com/guides/prism/latest/user-guide/opening_and_saving_prism_files.htm)：`Open`、`Save`、`Close`。
- [Changing graphs](https://www.graphpad.com/guides/prism/latest/user-guide/changing_graphs.htm)：标题、配色和轴范围命令；字面百分号转义。
- [Exporting a graph or layout](https://www.graphpad.com/guides/prism/latest/user-guide/exporting_a_graph_or_layout.htm)：格式、DPI 和颜色模式。
- [Exporting data, results or info tables](https://www.graphpad.com/guides/prism/latest/user-guide/exporting_data_results_or_info_tables.htm)：`ExportTable` 导出原生结果表。
- [Special purpose commands](https://www.graphpad.com/guides/prism/latest/user-guide/special_purpose_commands.htm)：`RecalcAll`、日志等命令。
- 安装目录中的 `PrismXMLSchema.xml`：以本机版本的数据表结构为准。
# 容器和输入文件维护的补充经验（2026-10-29）

维护 `.prism` ZIP 容器时，Python `ZipFile.writestr(ZipInfo, ...)` 会修改传入对象的偏移等字段。必须复制 `ZipInfo`（如 `copy.copy(entry)`）后写入新容器，否则仍在读取的源目录可能损坏并报 `Bad magic number for file header`。只复制允许修改的参数，保留图形二进制，再让 Prism 原生打开、重算、保存验证；Python 能读 ZIP 不等于 Prism 一定能打开。

读取 XLSX 时，由 `ExitStack` 明确管理传给 openpyxl 的文件流和工作簿；旧版只读行迭代器在提前中断时可能持有句柄，单独 `Workbook.close()` 不一定释放全部磁盘占用。未缓存公式仍应报错，不能为避免占用而忽略错误或把空值当作公式结果。

