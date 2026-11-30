#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
intro_tool.py - Unified deterministic tool for Introduction & Related Work writing.

Subcommands:
    inspect  --input-dir DIR --out CASE_BRIEF_JSON
    init     --case CASE_JSON --out RESULT_JSON
    check    --draft DRAFT_JSON [--brief CASE_BRIEF_JSON] [--out QA_JSON] [--strict]
    finalize --case CASE_JSON [--draft DRAFT_JSON] [--qa QA_JSON] [--status STATUS] [--reason TEXT] --out RESULT_JSON
    validate --case CASE_JSON --result RESULT_JSON
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

VALID_STATUSES = {"success", "partial", "undeterminable", "refused", "failed"}
PLACEHOLDER_RE = re.compile(r"\b(TODO|TBD|FIXME|XXX|PLACEHOLDER|INSERT_HERE)\b", re.I)
DOI_VALID_RE = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
BRACKET_CITE_RE = re.compile(r"\[\s*(\d+(?:\s*[,–\-−]\s*\d+)*)\s*\]")
LATEX_CITE_RE = re.compile(r"\\cite[a-zA-Z]*\{([^}]+)\}")
HYPE_OPENER_RE = re.compile(
    r"(近年来[^。]{0,40}(?:受到|引起|引发)[^。]{0,12}关注"
    r"|随着[^。]{0,40}(?:快速|迅速|蓬勃)[^。]{0,8}发展"
    r"|\b(?:in recent years|recently|nowadays)\b[^.]{0,90}"
    r"\b(?:attracted|drawn|received[^.]{0,20}attention|widespread attention|much attention|growing attention|significant attention)\b)",
    re.I,
)


def load_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def case_id_of(case: dict) -> str:
    return str(case.get("case_id") or case.get("id") or "unknown_case")


def extract_contract_fields(case: dict) -> dict[str, str]:
    oc = case.get("output_contract")
    fields: dict[str, str] = {}
    if oc is None:
        return fields
    if isinstance(oc, list):
        for it in oc:
            if isinstance(it, str):
                fields[it] = "any"
            elif isinstance(it, dict) and (it.get("name") or it.get("field") or it.get("key")):
                fields[str(it.get("name") or it.get("field") or it.get("key"))] = str(it.get("type", "any"))
        return fields
    if isinstance(oc, dict):
        props = oc.get("properties") or oc.get("fields")
        if isinstance(props, dict):
            for k, v in props.items():
                fields[str(k)] = str(v.get("type", "any") if isinstance(v, dict) else (v if isinstance(v, str) else "any"))
            return fields
        if isinstance(props, list):
            return extract_contract_fields({"output_contract": props})
        if isinstance(oc.get("required_fields"), list):
            return {str(x): "any" for x in oc["required_fields"]}
        meta = {"schema", "description", "version", "format"}
        for k, v in oc.items():
            if k not in meta:
                fields[str(k)] = str(v.get("type", "any") if isinstance(v, dict) else (v if isinstance(v, str) else "any"))
    return fields


def coerce_by_type(val, t: str):
    tl = (t or "any").lower()
    if tl in ("array", "list"):
        if isinstance(val, list):
            return val
        if val is None or val == "":
            return []
        return [val]
    if tl in ("object", "dict"):
        return val if isinstance(val, dict) else ({"value": val} if val not in (None, "") else {})
    if tl in ("string", "str"):
        return "" if val is None else (val if isinstance(val, str) else json.dumps(val, ensure_ascii=False))
    if tl in ("integer", "int"):
        return int(val) if isinstance(val, (int, float)) else 0
    if tl in ("number", "float"):
        return float(val) if isinstance(val, (int, float)) else 0.0
    if tl in ("boolean", "bool"):
        return bool(val)
    return val


def expand_bracket_nums(text: str) -> list[int]:
    nums: list[int] = []
    for m in BRACKET_CITE_RE.finditer(text or ""):
        for part in re.split(r"\s*,\s*", m.group(1)):
            if re.match(r"^\d+\s*[–\-−]\s*\d+$", part):
                a, b = [int(x) for x in re.split(r"\s*[–\-−]\s*", part)]
                if b >= a and b - a <= 50:
                    nums.extend(range(a, b + 1))
            elif part.isdigit():
                nums.append(int(part))
    return nums


def extract_latex_keys(text: str) -> list[str]:
    keys: list[str] = []
    for m in LATEX_CITE_RE.finditer(text or ""):
        for k in m.group(1).split(","):
            ks = k.strip()
            if ks:
                keys.append(ks)
    return keys


def cmd_inspect(input_dir: str, out_path: str | None) -> int:
    if not os.path.exists(input_dir) or not os.path.isdir(input_dir):
        err = {"fatal": "not_found", "input_dir": os.path.abspath(input_dir)}
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 2

    info = {
        "input_dir": os.path.abspath(input_dir),
        "materials": [],
        "reference_files": [],
        "instruction_files": [],
        "case": None,
        "contract_keys": [],
    }
    for dp, _, fns in os.walk(input_dir):
        for fn in sorted(fns):
            fp = os.path.join(dp, fn)
            ext = os.path.splitext(fn)[1].lower()
            rec = {"path": fp, "rel": os.path.relpath(fp, input_dir), "bytes": os.path.getsize(fp), "ext": ext}
            low = fn.lower()
            if low in ("case.json", "task.md") or "contract" in low:
                info["instruction_files"].append(rec)
            elif ext in (".bib", ".ris") or any(k in low for k in ("ref", "bib", "lit")):
                info["reference_files"].append(rec)
            else:
                info["materials"].append(rec)

    if not (info["materials"] or info["reference_files"] or info["instruction_files"]):
        err = {"fatal": "empty_input", "input_dir": os.path.abspath(input_dir)}
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 4

    cp = next((f["path"] for f in info["instruction_files"] if os.path.basename(f["path"]).lower() == "case.json"), None)
    if cp and os.path.exists(cp):
        c = load_json(cp)
        info["case"] = c
        info["contract_keys"] = list(extract_contract_fields(c).keys())

    if out_path:
        save_json(out_path, info)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def cmd_init(case_path: str, out_path: str) -> int:
    case = load_json(case_path)
    res = {
        "case_id": case_id_of(case),
        "status": "partial",
        "parse_status": "pending",
        "case_status": "incomplete",
        "overall": "partial",
        "status_reason": "initialized partial skeleton before introduction and related work drafting completes",
        "sources": [],
        "introduction": "",
        "related_work": "",
        "literature_groups": [],
        "research_gap": "",
        "contributions": [],
        "references": [],
        "evidence": [],
        "not_reported": [],
        "uncertainty": [],
        "conflicts": [],
        "verification": {"checks": []},
    }
    for k, t in extract_contract_fields(case).items():
        if k not in res:
            res[k] = coerce_by_type(None, t)
    save_json(out_path, res)
    print(json.dumps({"action": "init", "out": os.path.abspath(out_path), "case_id": res["case_id"]}, ensure_ascii=False, indent=2))
    return 0


def run_checks(draft: dict, brief: dict | None = None) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []

    raw_dump = json.dumps(draft, ensure_ascii=False)
    if PLACEHOLDER_RE.search(raw_dump):
        errors.append({"code": "placeholder_found", "detail": "Placeholder token (TODO/TBD/FIXME/PLACEHOLDER) found in draft"})

    intro = (draft.get("introduction") or "").strip()
    rel = (draft.get("related_work") or "").strip()
    gap = (draft.get("research_gap") or "").strip()
    groups = draft.get("literature_groups") or []
    contribs = draft.get("contributions") or []
    refs = draft.get("references") or []
    evs = draft.get("evidence") or []

    if not intro:
        errors.append({"code": "empty_section", "section": "introduction", "detail": "introduction is empty"})
    if not rel:
        errors.append({"code": "empty_section", "section": "related_work", "detail": "related_work is empty"})

    if intro and HYPE_OPENER_RE.search(intro[:220]):
        warnings.append({"code": "hype_opener_detected", "detail": "Introduction opens with generic hype phrase; prefer concrete scientific bottleneck"})
    if rel and not groups:
        warnings.append({"code": "chronological_listing_risk", "detail": "literature_groups[] is empty; ensure related_work is grouped by problem/method/evaluation dimensions"})
    if not gap:
        warnings.append({"code": "gap_unlinked", "detail": "research_gap is empty; derive gap explicitly from cited limitations or conflicts"})
    if not contribs:
        warnings.append({"code": "missing_contributions", "detail": "contributions[] is empty; list verifiable contributions aligned with methods/results"})

    # Check references, citations, group cited_keys & contribution grounding
    ref_ids = set()
    for idx, r in enumerate(refs, 1):
        rid = str(r.get("ref_id") or r.get("key") or r.get("id") or idx)
        ref_ids.add(rid)
        ref_ids.add(str(idx))
        doi = (r.get("doi") or "").strip()
        if doi and not DOI_VALID_RE.match(doi):
            errors.append({"code": "malformed_doi", "ref_id": rid, "doi": doi, "detail": f"Malformed DOI '{doi}' in reference {rid}"})

    combined_prose = f"{intro}\n{rel}\n{gap}"
    cited_nums = expand_bracket_nums(combined_prose)
    cited_keys = extract_latex_keys(combined_prose)
    for n in sorted(set(cited_nums)):
        if str(n) not in ref_ids and n > len(refs):
            errors.append({"code": "dangling_citation", "citation": f"[{n}]", "detail": f"In-text citation [{n}] missing from references[] (count={len(refs)})"})
    for k in sorted(set(cited_keys)):
        if k not in ref_ids:
            errors.append({"code": "dangling_citation", "citation": f"\\cite{{{k}}}", "detail": f"LaTeX citation key '{k}' missing from references[]"})
    for gi, grp in enumerate(groups):
        if isinstance(grp, dict):
            for ck in grp.get("cited_keys") or []:
                if str(ck).strip() and str(ck).strip() not in ref_ids:
                    errors.append({"code": "dangling_citation", "group_index": gi, "citation": str(ck), "detail": f"literature_groups[{gi}] cites unknown key '{ck}'"})

    for ci, c in enumerate(contribs):
        if isinstance(c, dict) and not (c.get("grounded_in") or "").strip():
            errors.append({"code": "missing_contribution_grounding", "contribution_id": c.get("id", f"C{ci+1}"), "detail": f"contributions[{ci}] missing grounded_in source/method reference"})

    if not evs and (intro or rel):
        errors.append({"code": "empty_evidence", "detail": "evidence[] is empty; ground claims in source facts or mark as author_judgment"})

    all_passed = len(errors) == 0
    return {
        "schema": "weekly-skill.intro_qa/1",
        "all_passed": all_passed,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "metrics": {
            "intro_chars": len(intro),
            "related_work_chars": len(rel),
            "literature_groups_count": len(groups),
            "contributions_count": len(contribs),
            "references_count": len(refs),
            "cited_count": len(set(cited_nums)) + len(set(cited_keys)),
            "evidence_count": len(evs),
        },
        "errors": errors,
        "warnings": warnings,
    }


def cmd_check(draft_path: str, brief_path: str | None, out_path: str | None, strict: bool) -> int:
    if not os.path.exists(draft_path):
        print(json.dumps({"error": f"draft not found: {draft_path}"}))
        return 2
    draft = load_json(draft_path)
    brief = load_json(brief_path) if brief_path and os.path.exists(brief_path) else None
    rep = run_checks(draft, brief)
    if out_path:
        save_json(out_path, rep)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if strict and not rep["all_passed"]:
        return 1
    return 0


def render_markdown(res: dict) -> str:
    title = res.get("title") or "Introduction and Related Work"
    lines = [f"# {title}", "", "## Introduction", "", res.get("introduction") or "", "", "## Related Work", "", res.get("related_work") or ""]
    if res.get("research_gap"):
        lines.extend(["", "### Research Gap", "", res["research_gap"]])
    if res.get("contributions"):
        lines.extend(["", "### Summary of Contributions", ""])
        for c in res["contributions"]:
            if isinstance(c, dict):
                lines.append(f"- **{c.get('id', 'C')}**: {c.get('statement', '')} *(Grounded in: {c.get('grounded_in', 'source')})*")
            else:
                lines.append(f"- {c}")
    if res.get("references"):
        lines.extend(["", "## References", ""])
        for idx, r in enumerate(res["references"], 1):
            auths = ", ".join(r.get("authors") or []) or "Unknown"
            title_r = (r.get("title") or "").strip().rstrip(".")
            venue_r = (r.get("venue") or "").strip()
            year_r = str(r.get("year") or "n.d.").strip()
            vy = f"{venue_r}, {year_r}" if venue_r else year_r
            doi = f" DOI: {r['doi']}." if r.get("doi") else ""
            lines.append(f"[{idx}] {auths}. {title_r}. {vy}.{doi}")
    return "\n".join(lines).strip() + "\n"


CONF_KW_RE = re.compile(r"\b(conference|proceedings|symposium|workshop|naacl|acl|emnlp|neurips|icml|iclr|cvpr|aaai|ijcai)\b", re.I)


def render_bibtex(refs: list[dict]) -> str:
    blocks = []
    for idx, r in enumerate(refs, 1):
        key = r.get("ref_id") or r.get("key") or f"ref{idx}"
        venue = r.get("venue") or ""
        etype = (r.get("entry_type") or "").lower()
        if not etype:
            etype = "inproceedings" if CONF_KW_RE.search(venue) else "article"
        auths = " and ".join(r.get("authors") or ["Unknown"])
        lines = [f"@{etype}{{{key},", f"  author = {{{auths}}},", f"  title = {{{r.get('title', '')}}},"]
        if venue:
            fld = "booktitle" if etype == "inproceedings" else "journal"
            lines.append(f"  {fld} = {{{venue}}},")
        if r.get("year"):
            lines.append(f"  year = {{{r['year']}}},")
        if r.get("doi"):
            lines.append(f"  doi = {{{r['doi']}}},")
        lines.append("}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def cmd_finalize(case_path: str, draft_path: str | None, qa_path: str | None, status_arg: str | None, reason_arg: str | None, out_path: str) -> int:
    case = load_json(case_path)
    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)

    draft = load_json(draft_path) if draft_path and os.path.exists(draft_path) else {}
    qa = load_json(qa_path) if qa_path and os.path.exists(qa_path) else None

    blocked_status = status_arg if status_arg in ("refused", "undeterminable", "failed") else None
    if qa is None and blocked_status is None and draft:
        qa = run_checks(draft)
    qa_passed = bool(qa and qa.get("all_passed") is True)
    has_prose = bool((draft.get("introduction") or "").strip() and (draft.get("related_work") or "").strip())

    if blocked_status:
        status, case_status, overall = blocked_status, "blocked", "blocked"
        status_reason = reason_arg or f"Blocked with status={blocked_status}"
    elif has_prose and (qa is None or qa_passed):
        status, case_status, overall = "success", "complete", "pass"
        status_reason = reason_arg or f"Introduction and Related Work drafted and verified ({len(draft.get('references') or [])} references, {len(draft.get('evidence') or [])} evidence items)."
    else:
        status, case_status, overall = "partial", "incomplete", "partial"
        status_reason = reason_arg or "Pending complete sections or QA resolution."

    errs = (qa or {}).get("errors") or []
    warns = (qa or {}).get("warnings") or []
    checks = [
        {"name": "sections_drafted", "status": "skipped" if blocked_status else ("pass" if has_prose else "fail")},
        {"name": "citations_and_doi_grounded", "status": "skipped" if blocked_status else ("fail" if any(e.get("code") in ("dangling_citation", "malformed_doi") for e in errs) else "pass")},
        {"name": "contributions_and_evidence_attributed", "status": "skipped" if blocked_status else ("fail" if any(e.get("code") in ("empty_evidence", "missing_contribution_grounding") for e in errs) else "pass")},
        {"name": "rhetoric_and_grouping", "status": "skipped" if blocked_status else ("warn" if warns else "pass")},
        {"name": "zero_placeholders", "status": "fail" if any(e.get("code") == "placeholder_found" for e in errs) else "pass"},
    ]

    artifacts = [
        {"name": os.path.basename(out_path), "path": os.path.basename(out_path), "format": "json"},
        {"name": "intro_and_related_work.md", "path": "intro_and_related_work.md", "format": "markdown"},
        {"name": "references.bib", "path": "references.bib", "format": "bibtex"},
    ]

    res = {
        "case_id": case_id_of(case),
        "status": status,
        "parse_status": "ok" if draft else "pending",
        "case_status": case_status,
        "overall": overall,
        "status_reason": status_reason,
        "title": draft.get("title") or "",
        "sources": draft.get("sources") or [],
        "introduction": draft.get("introduction") or "",
        "related_work": draft.get("related_work") or "",
        "literature_groups": draft.get("literature_groups") or [],
        "research_gap": draft.get("research_gap") or "",
        "contributions": draft.get("contributions") or [],
        "references": draft.get("references") or [],
        "evidence": draft.get("evidence") or [],
        "not_reported": draft.get("not_reported") or [],
        "uncertainty": list(draft.get("uncertainty") or []) + [w.get("detail") for w in warns if w.get("detail")],
        "conflicts": draft.get("conflicts") or [],
        "artifacts": artifacts,
        "qa_summary": qa.get("metrics") if qa else None,
        "verification": {"checks": checks},
    }

    md_text = render_markdown(res)
    alias_map = {
        "manuscript": md_text,
        "text": md_text,
        "draft": md_text,
        "summary": res["research_gap"] or res["status_reason"],
        "notes": "; ".join(str(x) for x in res["uncertainty"]) if res["uncertainty"] else "",
        "answer": md_text,
    }
    for k, t in extract_contract_fields(case).items():
        if k in res and res[k] is not None:
            res[k] = coerce_by_type(res[k], t)
        elif k in draft and draft[k] is not None:
            res[k] = coerce_by_type(draft[k], t)
        elif k in alias_map:
            res[k] = coerce_by_type(alias_map[k], t)
        else:
            res[k] = coerce_by_type("", t)

    save_json(out_path, res)
    with open(os.path.join(out_dir, "intro_and_related_work.md"), "w", encoding="utf-8") as f:
        f.write(md_text)
    with open(os.path.join(out_dir, "references.bib"), "w", encoding="utf-8") as f:
        f.write(render_bibtex(res["references"]))

    print(json.dumps({"out": os.path.abspath(out_path), "status": status, "case_status": case_status, "references": len(res["references"])}, ensure_ascii=False, indent=2))
    return 0


def cmd_validate(case_path: str, res_path: str) -> int:
    case = load_json(case_path)
    res = load_json(res_path)
    errs = []
    if res.get("case_id") != case_id_of(case):
        errs.append("case_id mismatch")
    for k in extract_contract_fields(case):
        if k not in res or res[k] is None:
            errs.append(f"missing or null contract key: {k}")
    if res.get("status") not in VALID_STATUSES:
        errs.append(f"invalid status: {res.get('status')}")
    if res.get("status") == "success":
        if not (res.get("introduction") or "").strip() or not (res.get("related_work") or "").strip():
            errs.append("status=success requires non-empty introduction and related_work")
    if PLACEHOLDER_RE.search(json.dumps(res, ensure_ascii=False)):
        errs.append("placeholder token found in result.json")
    out = {"valid": len(errs) == 0, "errors": errs, "status": res.get("status"), "case_status": res.get("case_status")}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["valid"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("inspect")
    pi.add_argument("--input-dir", default="/input")
    pi.add_argument("--out", default=None)

    pn = sub.add_parser("init")
    pn.add_argument("--case", required=True)
    pn.add_argument("--out", required=True)

    pc = sub.add_parser("check")
    pc.add_argument("--draft", required=True)
    pc.add_argument("--brief", default=None)
    pc.add_argument("--out", default=None)
    pc.add_argument("--strict", action="store_true")

    pf = sub.add_parser("finalize")
    pf.add_argument("--case", required=True)
    pf.add_argument("--draft", default=None)
    pf.add_argument("--qa", default=None)
    pf.add_argument("--status", default=None)
    pf.add_argument("--reason", default=None)
    pf.add_argument("--out", required=True)

    pv = sub.add_parser("validate")
    pv.add_argument("--case", required=True)
    pv.add_argument("--result", required=True)

    a = ap.parse_args(argv)
    if a.cmd == "inspect":
        return cmd_inspect(a.input_dir, a.out)
    if a.cmd == "init":
        return cmd_init(a.case, a.out)
    if a.cmd == "check":
        return cmd_check(a.draft, a.brief, a.out, a.strict)
    if a.cmd == "finalize":
        return cmd_finalize(a.case, a.draft, a.qa, a.status, a.reason, a.out)
    if a.cmd == "validate":
        return cmd_validate(a.case, a.result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
