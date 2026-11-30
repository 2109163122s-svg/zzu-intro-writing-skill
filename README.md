# zzu-intro-writing-skill (`weekly-skill/intro-writing 1.0.0`)

面向 **Bohrium AI Product Challenge｜写作08｜引言与相关工作写作** 的证据驱动学术引言与相关工作写作 Skill。

## 目录结构
- `SKILL.md`：4 步工作流、写作铁律与异常处置手册
- `scripts/intro_tool.py`：一体化确定性工具（`inspect` / `init` / `check` / `finalize` / `validate`），支持多格式输入探测、零 `null` 契约适配、引用与事实溯源核验、`intro_and_related_work.md` 与 `references.bib` 导出
- `scripts/selftest.py`：12 项回归与对抗测试套件
- `examples/result.example.json`：带 `_example_notice` 的标准输出示例

## 快速本地验证
```bash
python3 scripts/selftest.py
```
