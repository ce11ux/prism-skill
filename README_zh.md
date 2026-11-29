# prism-skill：Prism原生绘图与统计技能

[English](README.md)。Windows优先的非官方技能：复用模板，在Prism中重算、原生导出并核对数据，保留可编辑项目。不附带Prism软件、使用许可或实验数据，运行无需云服务或付费API。

## 安装

需要Windows、Python 3.10+和可用的GraphPad Prism。此次原生复测使用10.6.0.890/OLE，其他版本需验证。Excel输入需`pip install openpyxl`；可选PDF/PNG检查需`pip install pymupdf pillow`；CSV/TSV/JSON核心流程仅用标准库。

```powershell
git clone https://github.com/lLINLINLINl/prism-skill.git
python prism-skill/scripts/install_skill.py --dry-run
python prism-skill/scripts/install_skill.py
```

默认安装到`~/.codex/skills/prism-skill`，拒绝覆盖现有目录。见[迁移和回滚](references/migration.md)。重新打开助手或新建聊天刷新技能后，使用`$prism-skill`调用。

## 使用

通过`PRISM_EXE`或`--prism-exe`指定程序。中文路径可按实际Prism语言使用`--script-encoding gb18030`，默认UTF-8无BOM。doctor只检查路径，不代表接口/许可可用。

```powershell
python scripts/prism_plot.py profiles
python scripts/prism_plot.py plot --input examples/two-groups.csv --analysis welch-t --style bar-points --backend ole --output output --title "Synthetic demonstration" --compact
python scripts/prism_project.py inspect --project your-project.prism --compact
```

示例为预先固定的合成数据，不作真实效应证据。按实验设计选择检验、样本单位、误差条和比较族，不能根据显著性挑选方法。

[能力表](references/capabilities.md)统一列出支持范围。保留Welch/普通/配对t、Mann–Whitney、Wilcoxon、三组ANOVA+Tukey及Column/XY模板；方法修改器仅支持三种t检验。新增多表显式映射、结果子页选择、原生CSV精确核验、固定标注更新和串行导出，见[配置](references/workflows.md)。不支持通用Grouped/Survival导入或所有不透明关联的自动检测。

每次独立输出并保留源文件，仅关闭确认属于本次的Prism实例。清理失败停止，完整证据留在manifest。成功导出仍待视觉检查，必须检查最终PNG/PDF；磁盘文件不代表界面未保存状态。

## 测试与许可

```powershell
python -m unittest discover -s scripts -p "test_*.py" -v
```

[验收记录](docs/validation.md)区分实测与限制。持续集成仅跑Windows离线测试。反馈请附版本、脱敏输入和错误；不要直接上传含私人路径的manifest。

MIT许可，保留[来源](docs/provenance.md)及[NOTICE](NOTICE)。继承Achuan-2/prism-plot与本机经验；zygi技能仅借鉴思路，未复制文档、代码和XML资源。本项目非GraphPad官方产品。
