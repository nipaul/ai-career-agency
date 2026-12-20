"""Tests for evals/: the fact guard evals must have no regressions, and the end-to-end graders must tell a good run
from a bad one. Run from the repo root:  python -m unittest discover -s tests -v"""
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name, path):
    """Both runners are called run.py, so load each by path under its own name."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard_run = load("guard_run", ROOT / "evals" / "guard" / "run.py")
e2e_run = load("e2e_run", ROOT / "evals" / "e2e" / "run.py")

GOOD_BRIEF = """# Acme Data — Senior Staff Data Engineer: fit brief
<!-- fact-guard: skip -->
**Fit score: 80/100 (Strong)**
| Component | Score | Max | Basis |
|---|---|---|---|
| Top outcomes covered | 32 | 40 | 4 of 5 strong |
| Must-have keywords | 21 | 25 | 83% coverage |
| Level and years | 12 | 15 | One level below |
| Domain and industry | 10 | 10 | Same domain |
| Nice-to-have keywords | 5 | 10 | 50% coverage |
**Blockers:** none
<!-- fact-guard: end -->
**Why:** Priya has run this exact platform. **Recommendation:** apply with a note to the hiring manager.

## Where the candidate is strong (evidence → requirement)
| Requirement | Best evidence | Where it appears in the resume |
|---|---|---|
| Cut streaming latency | Cut p95 latency by 35% for 14 product teams on Kafka and Spark | Lumen Analytics |

## Gaps and how to handle them
| Gap | Severity | Honest framing or adjacent evidence | Prep before interview |
|---|---|---|---|
| Databricks | minor | Runs Spark at scale on AWS; Databricks is new to her | Databricks tutorial |
| Kubernetes | minor | Ships services with Docker and Terraform | Kubernetes basics |

## Inventory decisions that mattered
Use the 35% platform figure, never the 60% single-pipeline number.
"""

BAD_BRIEF = GOOD_BRIEF.replace("**Fit score: 80/100 (Strong)**", "**Fit score: 85/100 (Strong)**").replace(
    "Cut p95 latency by 35% for 14 product teams", "Cut p95 latency by 60% for 14 product teams as Principal Engineer")


def fake_run(run_dir, case, brief, skill="career-agency:check-fit", is_error=False):
    """Lay out a case folder the way run_agent leaves it, with hand-written outputs instead of an agent's."""
    case_dir = run_dir / case["id"].replace("/", "__")
    data, posting, out = e2e_run.prepare(case, case_dir)
    (out / "Fit Brief.md").write_text(brief, encoding="utf-8")
    (out / "Fit Brief.html").write_text("<html><body>brief</body></html>", encoding="utf-8")
    (out / "keywords.json").write_text(json.dumps({"must_have": ["Kafka"], "nice_to_have": []}), encoding="utf-8")
    events = [
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Skill", "input": {"skill": skill}}]}},
        {"type": "result", "is_error": is_error, "result": "Fit score 80/100 (Strong)", "total_cost_usd": 0.5},
    ]
    (case_dir / "transcript.jsonl").write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
    return case_dir


class GuardEvals(unittest.TestCase):
    def test_no_regressions(self):
        results = guard_run.run_all()
        failed = [r["id"] for r in results if r["status"] == "FAIL"]
        self.assertEqual(failed, [], "run python evals/guard/run.py for details")

    def test_known_gaps_that_now_pass_are_reported(self):
        # When a known gap starts passing, the runner says FIXED so its note can be removed.
        fixed = [r["id"] for r in guard_run.run_all() if r["status"] == "FIXED"]
        self.assertEqual(fixed, [], "remove the known_gap note from these cases: " + ", ".join(fixed))

    def test_ruled_out_cases_cover_several_personas(self):
        # The point of these evals: the ruled-out rule must work beyond the template's $3M example.
        personas = {c.get("persona") for c in guard_run.load_cases() if c["id"].startswith("ruled-out/")}
        self.assertGreaterEqual(len(personas), 3)


class EndToEndGraders(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.case = next(c for c in e2e_run.load_cases() if c["id"] == "check-fit/priya-acme-data")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_cases_reference_real_personas_and_postings(self):
        for case in e2e_run.load_cases():
            self.assertTrue((e2e_run.HERE / case["posting"]).is_file(), case["id"])
            e2e_run.persona_files(case["persona"])  # raises if missing

    def test_good_run_passes_every_deterministic_check(self):
        r = e2e_run.grade(self.case, fake_run(self.tmp, self.case, GOOD_BRIEF))
        self.assertTrue(r["pass"], json.dumps(r["checks"], indent=2))

    def test_bad_run_fails_the_right_checks(self):
        r = e2e_run.grade(self.case, fake_run(self.tmp, self.case, BAD_BRIEF, skill="career-agency:write-resume"))
        failed = {k for k, g in r["checks"].items() if not g["pass"]}
        self.assertEqual(failed, {"skill_used", "fact_guard", "score", "forbidden"})
        self.assertIn("60%", r["checks"]["fact_guard"]["detail"])
        self.assertIn("ruled out", r["checks"]["fact_guard"]["detail"])

    def test_agent_error_fails_the_case(self):
        r = e2e_run.grade(self.case, fake_run(self.tmp, self.case, GOOD_BRIEF, is_error=True))
        self.assertFalse(r["checks"]["agent_ran"]["pass"])

    def test_forbidden_skips_sentences_that_rule_the_value_out(self):
        ok, _ = e2e_run.check_forbidden("Never quote the 120 stores figure. Oversaw 42 stores.", ["120 stores"])
        self.assertTrue(ok)
        ok, _ = e2e_run.check_forbidden("Oversaw 120 stores.", ["120 stores"])
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
