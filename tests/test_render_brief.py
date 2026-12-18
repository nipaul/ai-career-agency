"""Tests for the Fit Brief HTML renderer and fit-score checks. Run from the repo root:
python -m unittest discover -s tests -v"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "check-fit" / "scripts" / "render_brief.py"
FIXTURE = ROOT / "tests" / "fixtures" / "fit-brief.example.md"
sys.path.insert(0, str(SCRIPT.parent))

import render_brief as rb  # noqa: E402


def brief(score="74", label="Good", blockers="none", rows=None):
    rows = rows or [("Top outcomes covered", 28, 40), ("Must-have keywords", 21, 25), ("Level and years", 12, 15),
                    ("Domain and industry", 8, 10), ("Nice-to-have keywords", 5, 10)]
    table = "\n".join(f"| {n} | {s} | {m} | basis |" for n, s, m in rows)
    return (f"# Acme — PM: fit brief\n**Fit score: {score}/100 ({label})**\n| Component | Score | Max | Basis |\n"
            f"|---|---|---|---|\n{table}\n**Blockers:** {blockers}\n\n## Gaps\nNone.\n")


class Score(unittest.TestCase):
    def problems(self, md):
        return rb.parse_score(md)[0]

    def test_fixture_is_valid(self):
        self.assertEqual(self.problems(FIXTURE.read_text(encoding="utf-8")), [])

    def test_sum_must_match_headline(self):
        self.assertTrue(any("should be 74" in p for p in self.problems(brief(score="80", label="Strong"))))

    def test_label_must_match_band(self):
        self.assertTrue(any("label" in p for p in self.problems(brief(label="Strong"))))

    def test_bands(self):
        self.assertEqual([rb.band(n) for n in (100, 80, 79, 60, 59, 0)],
                         ["Strong", "Strong", "Good", "Good", "Stretch", "Stretch"])

    def test_blocker_caps_at_59(self):
        ok = brief(score="59", label="Stretch", blockers="Degree required, none in inventory (capped at 59)")
        self.assertEqual(self.problems(ok), [])
        uncapped = brief(score="74", label="Good", blockers="Clearance required")
        self.assertTrue(any("should be 59" in p for p in self.problems(uncapped)))

    def test_max_must_total_100(self):
        rows = [("A", 30, 50), ("B", 20, 25), ("C", 10, 15), ("D", 5, 10), ("E", 9, 10)]
        self.assertTrue(any("not 100" in p for p in self.problems(brief(score="74", rows=rows))))

    def test_component_cannot_exceed_its_max(self):
        rows = [("A", 41, 40), ("B", 21, 25), ("C", 12, 15), ("D", 8, 10), ("E", 5, 10)]
        self.assertTrue(any("41 out of 40" in p for p in self.problems(brief(score="87", label="Strong", rows=rows))))

    def test_missing_score_is_reported(self):
        self.assertTrue(self.problems("# Acme — PM: fit brief\nNo score here.\n"))


class Render(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_html_has_score_card_first_and_no_raw_markup(self):
        page, problems = rb.render(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(problems, [])
        self.assertLess(page.index('class="score good"'), page.index("What they"))
        self.assertIn(">74</span>", page)
        self.assertNotIn("**", page)
        self.assertNotIn("<!--", page)
        self.assertEqual(page.count("<table>"), 2)  # evidence and gaps; the score table is the card
        self.assertNotIn("<script", page)
        self.assertFalse(re.search(r"(src|href)=\"https?:", page))  # self-contained

    def test_html_escapes_text(self):
        page, _ = rb.render(brief().replace("None.", "Needs <script>alert(1)</script> skills"))
        self.assertNotIn("<script>alert", page)

    def test_default_writes_html_and_keeps_md(self):
        with tempfile.TemporaryDirectory() as d:
            md = Path(d) / "Fit Brief.md"
            md.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
            r = self.run_script(str(md))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue((Path(d) / "Fit Brief.html").exists())
            self.assertTrue(md.exists())

    def test_drop_md_leaves_html_only(self):
        with tempfile.TemporaryDirectory() as d:
            md = Path(d) / "Fit Brief.md"
            md.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
            self.assertEqual(self.run_script(str(md), "--drop-md").returncode, 0)
            self.assertTrue((Path(d) / "Fit Brief.html").exists())
            self.assertFalse(md.exists())

    def test_bad_score_writes_nothing_and_keeps_md(self):
        with tempfile.TemporaryDirectory() as d:
            md = Path(d) / "Fit Brief.md"
            md.write_text(brief(score="99", label="Strong"), encoding="utf-8")
            r = self.run_script(str(md), "--drop-md")
            self.assertEqual(r.returncode, 1)
            self.assertIn("SCORE PROBLEM", r.stdout)
            self.assertFalse((Path(d) / "Fit Brief.html").exists())
            self.assertTrue(md.exists())


if __name__ == "__main__":
    unittest.main()
