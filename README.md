# zzu-intro-writing-skill (`weekly-skill/intro-writing 1.1.0`)

面向 **Bohrium AI Product Challenge｜写作08｜引言与相关工作写作** 的证据驱动学术引言与相关工作写作 Skill。

## 适用范围与已知边界
- **适用**：科研论文 Introduction 与 Related Work 的结构化撰写/改写（中英文），重点保障背景切入、文献按维度分组比较、研究空白推导、贡献 1:1 对齐及引用一致性。
- **离线校验边界**：`intro_tool.py check` 仅执行离线确定性校验（占位符、空章节、数字/LaTeX/分组悬空引用、DOI 语法格式 `malformed_doi`、`contributions[].grounded_in` 非空及套话开篇软告警），**不联网查验 DOI 在线真实性**。

## 目录结构
- `SKILL.md`：4 步工作流、写作铁律与异常处置手册
- `scripts/intro_tool.py`：一体化确定性工具（`inspect` / `init` / `check` / `finalize` / `validate`），零第三方依赖，导出 `result.json`（含 `artifacts[]`）、`intro_and_related_work.md` 与 `references.bib`（自动识别 `@inproceedings`）
- `scripts/selftest.py`：16 项回归与对抗测试套件
- `examples/result.example.json`：带 `_example_notice` 的合成输出示例

## 快速本地验证
```bash
python3 scripts/selftest.py
```
