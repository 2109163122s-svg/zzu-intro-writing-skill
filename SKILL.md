---
name: weekly-skill
description: Evidence-grounded academic Introduction and Related Work writing skill. Organizes background around concrete scientific bottlenecks, groups related work by problem/method/evaluation dimensions rather than chronological summaries, derives research gaps from cited limitations, aligns contributions 1:1 with actual methods/results, and verifies citations and claims deterministically.
---

# 写作08｜引言与相关工作写作（Evidence-Grounded Introduction & Related Work）

本 Skill 用于撰写或改写科研论文的 **Introduction（引言）** 与 **Related Work（相关工作）**，确保**立得住、分得清、说得实、对得上**，同时交付可继续编辑的 Markdown 文稿与全契约 `result.json`。

## 核心写作与核验铁律

1. **背景立得住**：从具体科学问题、领域脉络与技术瓶颈切入，**禁止空洞套话开篇**（如“近年来受到广泛关注” / `"In recent years, ... has attracted widespread attention"`）。
2. **相关工作分得清**：按**问题设定 / 技术路线 / 数据与评价维度**分组比较各工作的结论、适用条件与局限性，**禁止逐篇流水账罗列**。
3. **研究空白说得实**：空白必须由已引文献的共同局限、未覆盖场景或相互冲突推导得出；所有统计/实验断言须回溯输入材料中的具体来源，主观归纳须显式标注 `author_judgment`。
4. **贡献对得上**：`contributions[]` 必须与输入底稿中的实际方法、图表和实验结果 1:1 对应，**严禁夸大适用范围或编造未报告指标/DOI**。
5. **诚实边界**：材料缺失、未报告或相互冲突的事实分别写入 `not_reported[]`、`uncertainty[]` 与 `conflicts[]`。

## 路径与预算（64 请求 / 900 秒）

```bash
SKILL_DIR="/skills/weekly-skill"
[ -f "$SKILL_DIR/scripts/intro_tool.py" ] || SKILL_DIR="$(cd "$(dirname "$(find /skills /app -maxdepth 4 -name 'intro_tool.py' 2>/dev/null | head -n 1)")/.." && pwd)"
```

## 4 步执行流程

### Step 1：探测 `/input` 并初始化骨架
```bash
mkdir -p /app/work /app/output
python3 "$SKILL_DIR/scripts/intro_tool.py" inspect --input-dir /input --out /app/work/case_brief.json
python3 "$SKILL_DIR/scripts/intro_tool.py" init --case /input/case.json --out /app/output/result.json
```
仔细核对 `case_brief.json` 中的 `contract_keys`、`materials`（底稿、实验摘要、`.bib`/`.ris`/`.json`/`.pdf`）与 `/input/task.md` 的体裁/字数/语言要求。

### Step 2：阅读材料并起草 `/app/work/draft.json`
根据实际材料组织以下核心结构（仅使用材料中存在的事实与文献）：
```json
{
  "title": "论文标题或章节主题",
  "sources": ["输入底稿或文献文件名"],
  "style": "ieee | gbt7714 | apa",
  "introduction": "完整引言正文（含规范文内引用，如 [1] 或 \\cite{key}）",
  "related_work": "按主题/方法分组比较的相关工作正文",
  "literature_groups": [
    {
      "group_name": "路线A：...",
      "comparison_dimensions": ["问题设定", "方法路线", "适用条件与局限"],
      "cited_keys": ["ref1", "ref2"],
      "summary": "该组工作的共性结论与共同局限"
    }
  ],
  "research_gap": "由已引文献局限/冲突推导出的研究空白",
  "contributions": [
    {
      "id": "C1",
      "statement": "具体可核对的贡献陈述",
      "grounded_in": "对应输入材料中的方法/实验/图表依据"
    }
  ],
  "references": [
    {"ref_id": "ref1", "authors": ["..."], "title": "...", "year": "2024", "venue": "...", "doi": "..."}
  ],
  "evidence": [
    {"claim": "正文断言或数值", "source": "输入文件名/锚点", "kind": "source_fact | author_judgment"}
  ],
  "not_reported": [],
  "uncertainty": [],
  "conflicts": []
}
```

### Step 3：运行确定性检查（`check`）
```bash
python3 "$SKILL_DIR/scripts/intro_tool.py" check --draft /app/work/draft.json --brief /app/work/case_brief.json --out /app/work/qa_report.json --strict
```
- 硬错误（`rc=1`）：`placeholder_found`、`empty_section`、`dangling_citation`、`malformed_doi`、`missing_contribution_grounding`、`empty_evidence` —— 必须修正后重跑至 `rc=0`。
- 软告警（`warnings[]`，`rc=0` 不阻断）：`hype_opener_detected`、`chronological_listing_risk`、`gap_unlinked` —— 按需优化表达或保留在 `uncertainty[]`。

### Step 4：装配终版 `result.json` 与可编辑文稿并校验
```bash
python3 "$SKILL_DIR/scripts/intro_tool.py" finalize \
  --case /input/case.json \
  --draft /app/work/draft.json \
  --qa /app/work/qa_report.json \
  --out /app/output/result.json
python3 "$SKILL_DIR/scripts/intro_tool.py" validate --case /input/case.json --result /app/output/result.json
```
同步产出 `/app/output/result.json`、`/app/output/intro_and_related_work.md` 与 `/app/output/references.bib`。

## 异常处置（Failure Modes）
- **输入目录缺失/为空（`rc=2` / `rc=4`）或材料不足以支撑写作**：调用 `intro_tool.py finalize --case /input/case.json --status refused --reason "<具体原因>" --out /app/output/result.json`。
- **材料内部结论冲突**：保留双方引用并在 `conflicts[]` 明确列出，不擅自取舍。
