# prism-skill

[English](README.md) · 简体中文

[![离线测试](https://github.com/ce11ux/prism-skill/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ce11ux/prism-skill/actions/workflows/tests.yml?query=branch%3Amain)

沿用喜欢的 Prism 样式，换一批数据，导出还能继续编辑的新图。在 Codex 聊天中提出要求，助手整理数据、检查文件，GraphPad Prism 完成选定的统计分析和绘图。

| 更换数据前 | 更换数据后 |
|---|---|
| <img src="docs/images/native-example.png" width="260" alt="原合成数据的Prism原生图"> | <img src="docs/images/native-replaced.png" width="260" alt="沿用版式，更换合成数据后原生分析与ns标注更新"> |

两图均使用预先固定的合成数据，由 Prism 直接导出。沿用版式后，统计结果和关联标注随新数据更新。

## 运行条件

- Windows。
- Python 3.10 或更新版本，可在 PowerShell 中运行 `python`。
- 已安装并取得许可的 GraphPad Prism；本项目的原生验证使用 Prism 10.6.0.890。
- Codex，可读取本地文件并使用本地技能。以下安装和聊天步骤以 Codex 为例。

脚本在本机运行，Prism 需自行安装。使用 Git 下载项目时，还需要安装 Git。

## 安装

下载 [ZIP 压缩包](https://github.com/ce11ux/prism-skill/archive/refs/heads/main.zip)并解压。在解压后包含 `SKILL.md` 和 `scripts` 的文件夹中打开 PowerShell，运行：

```powershell
python scripts/install_skill.py --dry-run
python scripts/install_skill.py
```

第一条命令预览安装位置和文件数，第二条安装。默认位置为 `~/.codex/skills/prism-skill`，即 Windows 用户目录下的 `.codex/skills/prism-skill`。已有安装按[更新与回滚指南](references/migration.md)操作。

<details>
<summary>使用 Git 下载</summary>

已安装 Git 时，也可以在 PowerShell 中运行以下命令，再执行上面的两条安装命令：

```powershell
git clone https://github.com/ce11ux/prism-skill.git
cd prism-skill
```

</details>

<details>
<summary>Excel 与 PDF/PNG 检查所需的依赖</summary>

CSV、TSV 和 JSON 输入使用 Python 标准库。读取 Excel 或检查 PDF/PNG 时，另行安装：

```powershell
python -m pip install openpyxl pymupdf pillow
```

</details>

## 完成第一张图

安装后，在 Codex 中新建聊天，输入：

> 使用 $prism-skill，用自带的两组合成示例数据完成作图和统计分析，导出可编辑项目、PDF 和 PNG。

这一步使用技能自带的数据，无需准备自己的文件。助手会给出输出位置；打开 PNG 或 PDF 检查图形和标注。

## 日常作图

把数据表或 Prism 项目添加到聊天中，用 `$prism-skill` 提出要求。支持中文或英文。

| 想做什么 | 请求示例 |
|---|---|
| 从表格作图 | 用这份测量表作图，先确认实验设计、检验方法和误差条。 |
| 沿用喜欢的图 | 把这份 Prism 项目的数据换成新表，保留版式和配色，重算已有分析，另存项目并导出 PDF 和 PNG。 |
| 调整已保存的图 | 把纵坐标间隔改为 10，数据和统计分析保持原样。 |
| 导出多份项目 | 按我指定的顺序导出这些项目中的图表和统计结果页。 |
| 继续本版流程中断的任务 | 根据这份运行记录继续上次任务。 |

请说明每组代表什么、一个数据点代表什么，以及希望比较哪些组。同一对象的前后测量应说明对应关系，多个对象来自同一次实验也应注明。分析前确认检验方法和误差条。

## 会得到哪些文件

按任务类型生成以下文件：

| 文件 | 用途 |
|---|---|
| 可编辑的 `.prism` 项目 | 在 Prism 中继续修改新建或换数据后的图 |
| PNG 和 PDF | 放入文稿或组图 |
| 选定的统计结果表与 `results.json` | 核对原生结果和分析设置 |

每次新任务使用独立输出文件夹，源项目保留。任务结束后，程序会关闭自己启动的 Prism，保留原有窗口。

## 进阶用法

<details>
<summary>在 PowerShell 中运行示例</summary>

在下载或克隆后的仓库目录中运行。先把程序路径换成本机 Prism 的位置：

```powershell
$env:PRISM_EXE = "C:/Program Files/GraphPad/Prism 10/prism.exe"
python scripts/prism_plot.py doctor
python scripts/prism_plot.py profiles
python scripts/prism_plot.py plot --input examples/two-groups.csv --analysis welch-t --style bar-points --backend ole --output output --title "Synthetic example" --y-title "Response (a.u.)" --compact
```

`doctor` 检查程序位置，`profiles` 列出可用分析和图形配置。最后一条命令完成示例作图，结果保存在 `output` 下的新文件夹中。

</details>

<details>
<summary>配置重复任务与继续任务</summary>

重复作图可以使用任务配置（`job.json`），记录源项目、新数据和要导出的图。助手可以准备配置，[工作流指南](references/workflows.md)提供完整示例。

先检查配置，再开始运行：

```powershell
python scripts/prism_workflow.py plan --spec job.json --backend ole --compact
python scripts/prism_workflow.py replace --spec job.json --backend ole --output output --compact
```

预检会核对数据表、列名、图表选择和结果页。执行时逐值核对原生项目中的数据，并把输入、输出和已完成步骤保存在运行记录（`manifest.json`）中。

任务中途停止后，使用该次输出给出的记录路径：

```powershell
python scripts/prism_workflow.py resume --manifest output/workflow-ID/manifest.json --compact
```

`_work/` 保存已完成步骤的文件和暂存导出物，供中断后继续使用。继续前会核对原始输入、任务配置、相关脚本、保存文件及 Prism 运行程序；这些内容保持一致时，复用已完成步骤。文件复制失败可以从暂存导出物继续，无需重新打开 Prism。输入或代码变化时，用 `replace` 或 `export` 新建任务。

导出完成后，运行记录标为 `exported_preview_pending`，表示文件已生成，视觉检查待完成。

</details>

## 支持哪些流程

[能力表](references/capabilities.md)列出了当前输入和操作范围，包括 Column 及单 Y 列 XY 数据、已保存项目的编辑、模板复用、选定结果页与串行导出。统计模板覆盖 t 检验、Mann–Whitney、Wilcoxon，以及三组 ANOVA 和 Tukey 比较。

已有项目可以沿用其格式和分析设置。字体、线宽和标注等调整使用经过核验的模板或 Prism 界面；表格映射与标注配置见工作流指南。

## 常见问题

**安装提示目标已存在怎么办？** 安装器会保留已有目录，按[更新与回滚指南](references/migration.md)备份并更新。

**聊天中找不到技能怎么办？** 确认安装目录中有 `SKILL.md`，并且目录位于当前 Windows 用户的 `.codex/skills/prism-skill` 下；在 Codex 中新建聊天后调用 `$prism-skill`。

**找不到 Prism 怎么办？** 在聊天中提供本机 `prism.exe` 的完整路径。手动运行时，按进阶示例设置 `PRISM_EXE`。

**新表与模板的列名不一致怎么办？** 先核对分组含义，再让用于导入的新表列名和顺序与模板对应。替换流程会检查这两项。

**Prism 中的中文路径出现乱码怎么办？** 让助手尝试 GB18030 脚本编码；手动运行时加上 `--script-encoding gb18030`。默认是无 BOM 的 UTF-8，原生验证所用的中文版 Prism 采用 GB18030 脚本。

**怎么反馈问题？** 在[问题反馈](https://github.com/ce11ux/prism-skill/issues)中附上软件版本、命令和报错信息。分享记录前去掉私有路径与实验数据。

## 开发与许可

```powershell
python -m unittest discover -s scripts -p "test_*.py" -v
python scripts/check_docs.py
```

持续集成运行无需 Prism 即可完成的 Windows 测试，包括示例命令解析和本地文档链接检查。真实 Prism 操作的测试及历史测试状态说明见[验收记录](docs/validation.md)。欢迎提交改进，并附一个小示例和对所改行为的验证。

采用MIT许可，见 [LICENSE](LICENSE)、[NOTICE](NOTICE)和[来源说明](docs/provenance.md)。项目基于 [Achuan-2/prism-plot](https://github.com/Achuan-2/prism-plot)，由社区独立维护。GraphPad与Prism商标归其所有者。
