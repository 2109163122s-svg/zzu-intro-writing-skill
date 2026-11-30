#!/usr/bin/env python3
"""12 regression & adversarial tests for intro_tool.py."""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(SCRIPTS, "intro_tool.py")


def run(args: list[str], expect_rc: int = 0) -> str:
    p = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == expect_rc, f"rc={p.returncode} expected={expect_rc}\nargs={args}\nstdout={p.stdout}\nstderr={p.stderr}"
    return p.stdout


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        inp = os.path.join(td, "input")
        os.makedirs(inp, exist_ok=True)
        case_p = os.path.join(inp, "case.json")
        json.dump({
            "case_id": "intro-test-01",
            "output_contract": {
                "introduction": "str",
                "related_work": "str",
                "research_gap": "str",
                "contributions": "array",
                "references": "array",
                "zzz_unseen": "array",
            },
        }, open(case_p, "w", encoding="utf-8"))
        open(os.path.join(inp, "notes.md"), "w", encoding="utf-8").write("# Experiment Notes\nModelX improved accuracy by 4.2% on BenchmarkQ.\n")

        # 1. inspect missing dir -> rc=2, empty dir -> rc=4, valid dir -> rc=0
        run(["inspect", "--input-dir", os.path.join(td, "missing")], expect_rc=2)
        empty_d = os.path.join(td, "empty")
        os.makedirs(empty_d, exist_ok=True)
        run(["inspect", "--input-dir", empty_d], expect_rc=4)
        brief_p = os.path.join(td, "brief.json")
        run(["inspect", "--input-dir", inp, "--out", brief_p])

        # 2. init produces zero-null skeleton even for unseen contract keys
        res_p = os.path.join(td, "out", "result.json")
        run(["init", "--case", case_p, "--out", res_p])
        init_d = json.load(open(res_p, encoding="utf-8"))
        assert init_d["status"] == "partial" and init_d["zzz_unseen"] == []

        # 3. Valid draft passes check --strict
        good = {
            "title": "BenchmarkQ Evaluation",
            "sources": ["notes.md"],
            "introduction": "Evaluating tabular robustness under shift remains brittle [1].",
            "related_work": "Prior methods fall into two groups: tree ensembles [1] and neural tabular models [2].",
            "literature_groups": [
                {"group_name": "Tree Ensembles", "comparison_dimensions": ["setting", "limits"], "cited_keys": ["ref1"], "summary": "Strong on clean splits but sensitive to covariate shift."},
            ],
            "research_gap": "Neither group isolates calibration drift under feature corruption [1,2].",
            "contributions": [{"id": "C1", "statement": "ModelX improves accuracy by 4.2% on BenchmarkQ.", "grounded_in": "notes.md"}],
            "references": [
                {"ref_id": "ref1", "authors": ["A. Smith"], "title": "Tree Ensembles", "year": "2022", "venue": "ICML", "doi": "10.1000/test.1"},
                {"ref_id": "ref2", "authors": ["B. Lee"], "title": "Neural Tabular", "year": "2023", "venue": "NeurIPS", "doi": "10.1000/test.2"},
            ],
            "evidence": [{"claim": "4.2% improvement on BenchmarkQ", "source": "notes.md", "kind": "source_fact"}],
        }
        good_p = os.path.join(td, "good.json")
        qa_p = os.path.join(td, "qa.json")
        json.dump(good, open(good_p, "w", encoding="utf-8"))
        qa_rep = json.loads(run(["check", "--draft", good_p, "--brief", brief_p, "--out", qa_p, "--strict"]))
        assert qa_rep["all_passed"] is True and qa_rep["error_count"] == 0

        # 4-10. Hard error traps MUST fail check --strict (rc=1)
        for name, mut, code in [
            ("placeholder", lambda d: d.update({"research_gap": "TODO fill later"}), "placeholder_found"),
            ("empty_intro", lambda d: d.update({"introduction": ""}), "empty_section"),
            ("dangling_num", lambda d: d.update({"introduction": "Claim [99]."}), "dangling_citation"),
            ("empty_refs_dangling", lambda d: d.update({"references": [], "introduction": "Claim [99] and \\cite{ghost}."}), "dangling_citation"),
            ("group_dangling", lambda d: d["literature_groups"][0].update({"cited_keys": ["ref1", "r99"]}), "dangling_citation"),
            ("bad_doi", lambda d: d["references"][0].update({"doi": "not-a-doi"}), "malformed_doi"),
            ("empty_grounded_in", lambda d: d["contributions"][0].update({"grounded_in": ""}), "missing_contribution_grounding"),
            ("empty_ev", lambda d: d.update({"evidence": []}), "empty_evidence"),
        ]:
            bd = copy.deepcopy(good)
            mut(bd)
            bp = os.path.join(td, f"bad_{name}.json")
            json.dump(bd, open(bp, "w", encoding="utf-8"))
            rep = json.loads(run(["check", "--draft", bp, "--strict"], expect_rc=1))
            assert any(e["code"] == code for e in rep["errors"]), (name, rep["errors"])

        # 11. Soft hype_opener warning triggers on BOTH English & Chinese boilerplate without blocking check --strict (rc=0)
        for lang, sent in [
            ("en", "In recent years, deep learning has attracted widespread attention in medical imaging [1]."),
            ("zh", "近年来，深度学习在医学图像分析领域受到广泛关注 [1]。"),
        ]:
            hype = copy.deepcopy(good)
            hype["introduction"] = sent
            hp = os.path.join(td, f"hype_{lang}.json")
            json.dump(hype, open(hp, "w", encoding="utf-8"), ensure_ascii=False)
            hrep = json.loads(run(["check", "--draft", hp, "--strict"], expect_rc=0))
            assert hrep["all_passed"] is True and any(w["code"] == "hype_opener_detected" for w in hrep["warnings"]), (lang, hrep)

        # 12. finalize keeps status='success' even with unseen contract key, exports .md and @inproceedings .bib, declares artifacts[], validate passes
        run(["finalize", "--case", case_p, "--draft", good_p, "--qa", qa_p, "--out", res_p])
        fin = json.load(open(res_p, encoding="utf-8"))
        assert fin["status"] == "success" and fin["case_status"] == "complete" and fin["zzz_unseen"] == []
        assert isinstance(fin.get("artifacts"), list) and len(fin["artifacts"]) == 3
        bib_txt = open(os.path.join(td, "out", "references.bib"), encoding="utf-8").read()
        assert "@inproceedings{ref1," in bib_txt, bib_txt
        assert os.path.exists(os.path.join(td, "out", "intro_and_related_work.md"))
        run(["validate", "--case", case_p, "--result", res_p])

        # 13. Refused status handling
        ref_p = os.path.join(td, "ref", "result.json")
        run(["finalize", "--case", case_p, "--status", "refused", "--reason", "Missing source draft", "--out", ref_p])
        assert json.load(open(ref_p, encoding="utf-8"))["status"] == "refused"
        run(["validate", "--case", case_p, "--result", ref_p])

        # 14. examples/result.example.json schema sync guard & GITHUB_URL.txt has no UTF-8 BOM
        gh_p = os.path.join(os.path.dirname(SCRIPTS), "GITHUB_URL.txt")
        if os.path.exists(gh_p):
            assert open(gh_p, "rb").read().startswith(b"https://"), "GITHUB_URL.txt must not start with UTF-8 BOM"
        ex_p = os.path.join(os.path.dirname(SCRIPTS), "examples", "result.example.json")
        if os.path.exists(ex_p):
            ex_d = json.load(open(ex_p, encoding="utf-8"))
            assert "_example_notice" in ex_d and ex_d["status"] == "success" and len(ex_d.get("artifacts", [])) == 3
            assert {c["name"] for c in ex_d["verification"]["checks"]} == {c["name"] for c in fin["verification"]["checks"]}

        # 15. finalize WITHOUT --qa runs internal check (no fail-open on bad draft)
        bad_ev_p = os.path.join(td, "bad_empty_ev.json")
        noqa_res_p = os.path.join(td, "noqa_out", "result.json")
        run(["finalize", "--case", case_p, "--draft", bad_ev_p, "--out", noqa_res_p])
        noqa_d = json.load(open(noqa_res_p, encoding="utf-8"))
        assert noqa_d["status"] == "partial" and noqa_d["case_status"] == "incomplete", noqa_d

        # 16. Legitimate 'received' (e.g. IRB approval) does NOT trigger false-positive hype warning
        irb = copy.deepcopy(good)
        irb["introduction"] = "Recently, we received institutional review board approval and enrolled 40 patients [1]."
        irb_p = os.path.join(td, "irb.json")
        json.dump(irb, open(irb_p, "w", encoding="utf-8"))
        irb_rep = json.loads(run(["check", "--draft", irb_p, "--strict"], expect_rc=0))
        assert irb_rep["warning_count"] == 0, irb_rep["warnings"]

    print("ALL 16 INTRO-WRITING REGRESSION & ADVERSARIAL SUITES PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
