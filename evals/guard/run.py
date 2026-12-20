#!/usr/bin/env python3
"""Run the fact guard evals in evals/guard/cases.json and print a scorecard.

Each case puts one document through the real guard (skills/write-resume/scripts/check_resume.py) against a persona's
inventory and compares what it flags with what it should flag. The cases use three personas with different careers
and different ruled-out values, so a pass means the rule works in general, not only on the template's examples.

Usage (from the repository root):
    python evals/guard/run.py                 # scorecard; exit 1 if a case that should pass fails
    python evals/guard/run.py --verbose       # also print what every case flagged
    python evals/guard/run.py --json out.json # also write the results as JSON

Case statuses:
    pass       the guard flagged exactly what it should
    FAIL       a regression: the guard missed something or flagged something it shouldn't
    known gap  the case describes behaviour the guard doesn't have yet (see the case's "known_gap" note)
    FIXED      a known gap now passes: remove its "known_gap" note so it guards against regressions
Standard library only.
"""
import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "skills" / "write-resume" / "scripts"))
sys.path.insert(0, str(HERE.parent))

import check_resume as cr  # noqa: E402
from personas import persona_files  # noqa: E402

CASES = HERE / "cases.json"


def load_cases(path=CASES):
    return json.loads(Path(path).read_text(encoding="utf-8"))["cases"]


def strip_note(flag):
    """'$3M  (ruled out by D3)' -> '$3M'."""
    return flag.split("  (")[0]


def compare(found, expect):
    """Per category: (matched expected values, missed expected values, unexpected flags)."""
    out = {}
    for cat in set(found) | set(expect):
        flags = [strip_note(f) for f in found.get(cat, [])]
        want = expect.get(cat, [])
        hit = [w for w in want if any(w in f for f in flags)]
        miss = [w for w in want if w not in hit]
        extra = [f for f in flags if not any(w in f for w in want)]
        out[cat] = (hit, miss, extra)
    return out


def run_case(case, tmp):
    if "inventory" in case:
        inv = Path(tmp) / f"{case['id'].replace('/', '_')}.md"
        inv.write_text(case["inventory"], encoding="utf-8")
    else:
        inv = persona_files(case["persona"])["inventory"]
    allow = list(case.get("allow", []))
    text = case["text"]
    if case.get("doc_type") == "md":
        text, md_allow = cr.md_text(text)
        allow += md_allow
    found = cr.check_facts(text, inv, allow)
    detail = compare(found, case.get("expect", {}))
    ok = all(not miss and not extra for _, miss, extra in detail.values())
    if case.get("known_gap"):
        status = "FIXED" if ok else "known gap"
    else:
        status = "pass" if ok else "FAIL"
    return {"id": case["id"], "group": case.get("group", ""), "status": status,
            "found": {k: v for k, v in found.items() if v}, "expect": case.get("expect", {}),
            "detail": detail, "known_gap": case.get("known_gap")}


def run_all(cases=None):
    cases = load_cases() if cases is None else cases
    with tempfile.TemporaryDirectory() as tmp:
        return [run_case(c, tmp) for c in cases]


def category_scores(results):
    """True positives, false negatives and false positives per category, over the cases expected to pass."""
    score = defaultdict(lambda: [0, 0, 0])
    for r in results:
        if r["known_gap"]:
            continue
        for cat, (hit, miss, extra) in r["detail"].items():
            score[cat][0] += len(hit)
            score[cat][1] += len(miss)
            score[cat][2] += len(extra)
    return dict(score)


def report(results, verbose=False):
    lines = []
    width = max(len(r["id"]) for r in results)
    group = None
    for r in results:
        if r["group"] != group:
            group = r["group"]
            lines.append(f"\n{group}")
        lines.append(f"  {r['status']:<10} {r['id']:<{width}}")
        if r["status"] in ("FAIL", "FIXED") or verbose:
            for cat, (hit, miss, extra) in sorted(r["detail"].items()):
                if miss:
                    lines.append(f"             missed {cat}: {', '.join(miss)}")
                if extra:
                    lines.append(f"             unexpected {cat}: {', '.join(extra)}")
            if verbose and r["found"]:
                lines.append(f"             flagged: {json.dumps(r['found'])}")
        if r["status"] == "known gap" and verbose:
            lines.append(f"             why: {r['known_gap']}")

    lines.append("\nPer category (cases expected to pass)")
    lines.append(f"  {'category':<12} {'caught':>6} {'missed':>6} {'false flags':>11}")
    for cat, (tp, fn, fp) in sorted(category_scores(results).items()):
        if tp or fn or fp:
            lines.append(f"  {cat:<12} {tp:>6} {fn:>6} {fp:>11}")

    counts = defaultdict(int)
    for r in results:
        counts[r["status"]] += 1
    lines.append("\n" + " · ".join(f"{counts[s]} {s}" for s in ("pass", "FAIL", "known gap", "FIXED") if counts[s]))
    return "\n".join(lines)


def main(argv):
    results = run_all()
    print(report(results, verbose="--verbose" in argv))
    if "--json" in argv:
        out = Path(argv[argv.index("--json") + 1])
        out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return 1 if any(r["status"] == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
