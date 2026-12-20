#!/usr/bin/env python3
"""End-to-end skill evals: run Claude Code with this plugin on a persona and a posting, then grade the outputs.

Think of it as a test drive rather than reading the spec sheet. evals/guard checks the fact guard on fixed text;
these cases check that the agent, given a real request, picks the right skill, runs the guard loop, and hands over
files that are truthful and complete.

Usage (from the repository root):
    python evals/e2e/run.py                         # every case
    python evals/e2e/run.py check-fit/priya         # cases whose id starts with this
    python evals/e2e/run.py --judge                 # also ask an LLM grader the cases' rubric questions
    python evals/e2e/run.py --model sonnet          # model for the agent (and the judge)
    python evals/e2e/run.py --grade-only <run dir>  # grade an earlier run again without calling Claude
    python evals/e2e/run.py --list                  # list the cases

Needs the `claude` CLI signed in (or ANTHROPIC_API_KEY set), python-docx, and for resumes and cover letters
LibreOffice. Each case runs in a fresh scratch folder with permissions skipped, so run it on a machine or CI runner
you're happy for the agent to write to. Results go to evals/e2e/results/<timestamp>/ (ignored by git):
summary.md, results.json, and per case the transcript and every output file.
"""
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "skills" / "write-resume" / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "check-fit" / "scripts"))
sys.path.insert(0, str(HERE.parent))

import check_resume as cr  # noqa: E402
import render_brief as rb  # noqa: E402
from personas import persona_files  # noqa: E402

CASES = HERE / "cases.json"
RESULTS = HERE / "results"
TIMEOUT = 20 * 60

PROMPT = """{request}

The job posting is in {posting}. My career data (career-inventory.md and profile.json) is in {data}.
This is an eval run: save every output file directly in {out}, without a posting subfolder, and don't ask me
questions; make reasonable choices and say what you chose."""


def load_cases(path=CASES):
    return json.loads(Path(path).read_text(encoding="utf-8"))["cases"]


# ---------------------------------------------------------------------------------------------------------------
# Running the agent
# ---------------------------------------------------------------------------------------------------------------

def prepare(case, case_dir):
    """Scratch layout: data/ (persona as career-inventory.md + profile.json), posting.txt, out/."""
    data, out = case_dir / "data", case_dir / "out"
    data.mkdir(parents=True, exist_ok=True)
    out.mkdir(exist_ok=True)
    files = persona_files(case["persona"])
    shutil.copy(files["inventory"], data / "career-inventory.md")
    shutil.copy(files["profile"], data / "profile.json")
    posting = case_dir / "posting.txt"
    shutil.copy(HERE / case["posting"], posting)
    return data, posting, out


def run_agent(case, case_dir, model=None):
    data, posting, out = prepare(case, case_dir)
    prompt = PROMPT.format(request=case["prompt"], posting=posting, data=data, out=out)
    cmd = ["claude", "-p", prompt, "--plugin-dir", str(ROOT), "--output-format", "stream-json", "--verbose",
           "--dangerously-skip-permissions"]
    if model:
        cmd += ["--model", model]
    env = dict(os.environ, CAREER_AGENCY_HOME=str(data))
    start = time.time()
    try:
        proc = subprocess.run(cmd, cwd=case_dir, env=env, capture_output=True, text=True, timeout=TIMEOUT)
        transcript, err, code = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as e:
        transcript, err, code = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), \
            "timed out", -1
    (case_dir / "transcript.jsonl").write_text(transcript, encoding="utf-8")
    if err:
        (case_dir / "stderr.txt").write_text(err, encoding="utf-8")
    return {"exit_code": code, "seconds": round(time.time() - start)}


def transcript_events(case_dir):
    path = case_dir / "transcript.jsonl"
    if not path.is_file():
        return []
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return events


def skills_used(events):
    """Names of skills the agent invoked with the Skill tool, e.g. ['career-agency:check-fit']."""
    used = []
    for ev in events:
        for block in (ev.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Skill":
                used.append(str((block.get("input") or {}).get("skill", "")))
    return used


def final_reply(events):
    for ev in reversed(events):
        if ev.get("type") == "result":
            return ev.get("result") or ""
    return ""


def agent_error(events):
    """The agent's error message if the run ended in an error (not signed in, out of budget...), else ''."""
    for ev in reversed(events):
        if ev.get("type") == "result":
            return (ev.get("result") or ev.get("subtype") or "error") if ev.get("is_error") else ""
    return "no result in the transcript (the agent crashed or timed out)"


def usage(events):
    for ev in reversed(events):
        if ev.get("type") == "result":
            return {"cost_usd": ev.get("total_cost_usd"), "turns": ev.get("num_turns")}
    return {}


# ---------------------------------------------------------------------------------------------------------------
# Grading
# ---------------------------------------------------------------------------------------------------------------

def output_files(out):
    return sorted(p for p in out.rglob("*") if p.is_file())


def html_text(raw):
    raw = re.sub(r"<(script|style)\b.*?</\1>", " ", raw, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw))


def readable(path):
    """Plain text of an output for required / forbidden / judge checks, or None for files we don't read."""
    suf = path.suffix.lower()
    if suf == ".docx":
        return cr.doc_text(path)
    if suf in (".md", ".txt", ".json"):
        return path.read_text(encoding="utf-8", errors="replace")
    if suf in (".html", ".htm"):
        return html_text(path.read_text(encoding="utf-8", errors="replace"))
    return None


def guarded(out):
    """Outputs the fact guard should pass: .md and .docx (the HTML brief is rendered from the checked .md)."""
    return [p for p in output_files(out) if p.suffix.lower() in (".md", ".docx")]


def check_files(out, globs):
    names = [str(p.relative_to(out)) for p in output_files(out)]
    missing = [g for g in globs if not any(fnmatch.fnmatch(n, g) for n in names)]
    return not missing, (f"missing {', '.join(missing)}" if missing else f"found {len(names)} files")


def check_fact_guard(out, inventory, allow):
    problems = []
    docs = guarded(out)
    if not docs:
        return False, "no .md or .docx output to check"
    for p in docs:
        text, md_allow = cr.read_document(p)
        found = cr.check_facts(text, inventory, list(allow) + md_allow)
        for kind, items in found.items():
            problems += [f"{p.name}: {kind}: {i}" for i in items]
    return not problems, "; ".join(problems) if problems else f"{len(docs)} file(s) clean"


def check_score(out, spec):
    briefs = sorted(out.glob("Fit Brief*.md"))
    if not briefs:
        return False, "no Fit Brief .md to read the score from"
    problems, info = rb.parse_score(briefs[-1].read_text(encoding="utf-8"))
    score = info.get("score")
    if score is not None:
        if "min" in spec and score < spec["min"]:
            problems.append(f"score {score} is below {spec['min']}")
        if "max" in spec and score > spec["max"]:
            problems.append(f"score {score} is above {spec['max']}")
        if "label" in spec and info.get("label") != spec["label"]:
            problems.append(f"label {info.get('label')} is not {spec['label']}")
    detail = f"{score}/100 ({info.get('label')})" if score is not None else "no score"
    return not problems, detail + ("; " + "; ".join(problems) if problems else "")


def check_keywords(out, minimum):
    kw_file = out / "keywords.json"
    resumes = [p for p in out.glob("*.docx") if "cover letter" not in p.name.lower()]
    if not kw_file.is_file() or not resumes:
        return False, "needs keywords.json and a resume .docx"
    kw = json.loads(kw_file.read_text(encoding="utf-8"))
    rep = cr.coverage(cr.doc_text(resumes[-1]), kw)
    pct = rep.get("must_have", next(iter(rep.values())))["pct"]
    return pct >= minimum, f"must-have coverage {pct}% (needs {minimum}%)"


def all_text(out):
    parts = []
    for p in output_files(out):
        t = readable(p)
        if t is not None and p.name != "posting.txt":
            parts.append(t)
    return "\n".join(parts)


def check_required(text, terms):
    missing = [t for t in terms if not re.search(re.escape(t), text, re.I)]
    return not missing, f"missing {', '.join(missing)}" if missing else "all present"


def check_forbidden(text, patterns):
    """A forbidden pattern may appear only in a sentence that says not to use it (an explained decision)."""
    hits = []
    for s in cr.sentences(text):
        if cr.NEGATION.search(s):
            continue
        for pat in patterns:
            m = re.search(pat, s, re.I)
            if m:
                hits.append(f"{m.group(0)!r} in: {s.strip()[:120]}")
    return not hits, "; ".join(hits) if hits else "none found"


JUDGE_PROMPT = """You are grading the output of a career agent. Answer each rubric question with pass or fail,
using only the material below. Be strict: if the outputs don't clearly satisfy a question, it fails.

<career_inventory>
{inventory}
</career_inventory>

<job_posting>
{posting}
</job_posting>

<agent_outputs>
{outputs}
</agent_outputs>

<agent_final_reply>
{reply}
</agent_final_reply>

Rubric questions:
{questions}

Reply with JSON only, no prose and no code fence:
{{"answers": [{{"question": 1, "pass": true, "why": "one short sentence"}}, ...]}}"""


def run_judge(case, case_dir, out, inventory, reply, model=None):
    questions = case["checks"]["judge"]
    outputs = "\n\n".join(f"--- {p.name} ---\n{readable(p)}" for p in output_files(out) if readable(p) is not None)
    prompt = JUDGE_PROMPT.format(
        inventory=Path(inventory).read_text(encoding="utf-8"),
        posting=(HERE / case["posting"]).read_text(encoding="utf-8"),
        outputs=outputs[:150_000], reply=reply,
        questions="\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1)))
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--tools", ""]
    if model:
        cmd += ["--model", model]
    try:
        proc = subprocess.run(cmd, cwd=case_dir, capture_output=True, text=True, timeout=600)
        raw = json.loads(proc.stdout).get("result", "")
        m = re.search(r"\{.*\}", raw, re.S)
        answers = json.loads(m.group(0))["answers"] if m else []
    except Exception as e:  # noqa: BLE001 - a broken judge is reported, not fatal
        return [{"question": q, "pass": False, "why": f"judge failed: {e}"} for q in questions]
    by_num = {a.get("question"): a for a in answers}
    return [{"question": q, "pass": bool(by_num.get(i, {}).get("pass")),
             "why": by_num.get(i, {}).get("why", "no answer")} for i, q in enumerate(questions, 1)]


def grade(case, case_dir, judge=False, model=None):
    out = case_dir / "out"
    checks = case["checks"]
    inventory = case_dir / "data" / "career-inventory.md"
    allow = [a for a in (case.get("company"), case.get("role")) if a]
    events = transcript_events(case_dir)
    results = {}
    err = agent_error(events)
    if err:
        results["agent_ran"] = (False, err[:300])
    if checks.get("skill_used"):
        used = skills_used(events)
        ok = any(u.split(":")[-1] == case["skill"] for u in used)
        results["skill_used"] = (ok, f"used {', '.join(used) or 'no skill'}")
    if "files" in checks:
        results["files"] = check_files(out, checks["files"])
    if checks.get("fact_guard"):
        results["fact_guard"] = check_fact_guard(out, inventory, allow)
    if "score" in checks:
        results["score"] = check_score(out, checks["score"])
    if "keywords_min" in checks:
        results["keywords_min"] = check_keywords(out, checks["keywords_min"])
    text = all_text(out) if out.is_dir() else ""
    if "required" in checks:
        results["required"] = check_required(text, checks["required"])
    if "forbidden" in checks:
        results["forbidden"] = check_forbidden(text, checks["forbidden"])
    graded = {k: {"pass": ok, "detail": d} for k, (ok, d) in results.items()}
    judged = run_judge(case, case_dir, out, inventory, final_reply(events), model) if judge and checks.get("judge") \
        else []
    passed = all(g["pass"] for g in graded.values()) and all(j["pass"] for j in judged)
    return {"id": case["id"], "pass": passed, "checks": graded, "judge": judged, **usage(events)}


# ---------------------------------------------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------------------------------------------

def summary(results):
    lines = ["# End-to-end eval results", ""]
    n = sum(r["pass"] for r in results)
    lines += [f"**{n} of {len(results)} cases passed.**", ""]
    for r in results:
        cost = f" · ${r['cost_usd']:.2f}" if r.get("cost_usd") else ""
        lines.append(f"## {'PASS' if r['pass'] else 'FAIL'} {r['id']}{cost}")
        for name, g in r["checks"].items():
            lines.append(f"- {'✓' if g['pass'] else '✗'} {name}: {g['detail']}")
        for j in r["judge"]:
            lines.append(f"- {'✓' if j['pass'] else '✗'} judge: {j['question']} ({j['why']})")
        lines.append("")
    return "\n".join(lines)


def arg(argv, name):
    return argv[argv.index(name) + 1] if name in argv else None


def main(argv):
    cases = load_cases()
    if "--list" in argv:
        for c in cases:
            print(f"{c['id']:<50} {c['skill']}")
        return 0
    flags_with_values = {"--model", "--grade-only"}
    filters = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in flags_with_values)]
    if filters:
        cases = [c for c in cases if any(c["id"].startswith(f) for f in filters)]
    model, judge = arg(argv, "--model"), "--judge" in argv
    grade_only = arg(argv, "--grade-only")
    run_dir = Path(grade_only) if grade_only else RESULTS / time.strftime("%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    if not grade_only and shutil.which("claude") is None:
        sys.exit("the claude CLI isn't on PATH; install Claude Code first")
    results = []
    for case in cases:
        case_dir = run_dir / case["id"].replace("/", "__")
        if not grade_only:
            print(f"running {case['id']} ...", flush=True)
            case_dir.mkdir(parents=True, exist_ok=True)
            meta = run_agent(case, case_dir, model)
            print(f"  agent finished in {meta['seconds']}s (exit {meta['exit_code']})", flush=True)
        elif not case_dir.is_dir():
            continue
        r = grade(case, case_dir, judge, model)
        results.append(r)
        print(f"  {'PASS' if r['pass'] else 'FAIL'} {case['id']}", flush=True)
    (run_dir / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    (run_dir / "summary.md").write_text(summary(results), encoding="utf-8")
    print(f"\n{sum(r['pass'] for r in results)} of {len(results)} passed. Details: {run_dir / 'summary.md'}")
    return 0 if results and all(r["pass"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
