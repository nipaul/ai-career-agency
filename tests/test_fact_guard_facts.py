"""Tests for the fact guard's non-numeric checks (employers, titles, dates, technologies, org lines) and for running
it on Fit Brief.md / Outreach.md. Run from the repo root:  python -m unittest discover -s tests -v"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "write-resume"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(SKILL / "scripts"))

import check_resume as cr  # noqa: E402

INVENTORY = SKILL / "templates" / "career-inventory.example.md"
HARBOR = "Harbor Health Systems | Full-time | Portland, OR, USA | Jun 2021 – Present"
BRIGHTLINE = "Brightline Software | Seattle, WA, USA | Mar 2016 – May 2021"


def check(text, allow=()):
    return cr.check_facts(text, INVENTORY, allow)


def clean(found):
    return {k: v for k, v in found.items() if v}


class Employers(unittest.TestCase):
    def test_inventory_employers_pass(self):
        self.assertEqual(check("At Harbor Health I cut no-shows; earlier I joined Brightline Software.")["employer"], [])

    def test_invented_employer_is_flagged(self):
        self.assertEqual(check("Previously at Google, I led payments.")["employer"], ["Google"])

    def test_employer_name_stops_at_sentence_end(self):
        text = "I shipped v2 of the REST API, adopted by 60 partner integrations at Brightline Software. Open to connecting?"
        self.assertEqual(check(text)["employer"], [])
        self.assertEqual(check("I was at Google. Then Harbor Health.")["employer"], ["Google"])

    def test_target_company_is_allowed(self):
        self.assertEqual(check("I'd love to bring this to the team at Acme Health.", ["Acme Health"])["employer"], [])
        self.assertEqual(check("I'd love to bring this to the team at Acme Health.")["employer"], ["Acme Health"])


class Titles(unittest.TestCase):
    def test_inventory_titles_pass(self):
        self.assertEqual(check("As Senior Product Manager, and Product Owner for Patient Access.")["title"], [])

    def test_inflated_title_is_flagged(self):
        self.assertEqual(check("Principal Product Manager")["title"], ["Principal Product Manager"])
        self.assertEqual(check("I served as Head of Growth.")["title"], ["Head of Growth"])

    def test_target_role_and_hiring_manager_are_allowed(self):
        text = "Dear Hiring Manager, I'm applying for the Group Product Manager role."
        self.assertEqual(check(text, ["Group Product Manager"])["title"], [])

    def test_title_must_belong_to_the_role(self):
        # "Senior Product Manager" is in the inventory, but only for Harbor Health, not Brightline.
        found = check(f"Senior Product Manager\n{BRIGHTLINE}")
        self.assertEqual(len(found["title"]), 1)
        self.assertTrue(found["title"][0].startswith("Senior Product Manager"))
        self.assertEqual(check(f"Product Manager, Platform\n{BRIGHTLINE}")["title"], [])


class Dates(unittest.TestCase):
    def test_inventory_dates_pass(self):
        self.assertEqual(check(f"{HARBOR}\n{BRIGHTLINE}\nCedar & Co | Austin, TX | 2010 – 2016")["date"], [])

    def test_wrong_dates_are_flagged(self):
        self.assertEqual(check("Brightline Software, Jan 2015 – May 2021")["date"], ["Jan 2015"])
        self.assertEqual(check("Software engineer since 2008.")["date"], ["2008"])

    def test_month_spelling_and_letter_dates(self):
        self.assertEqual(check("Joined Brightline in March 2016.")["date"], [])
        self.assertEqual(clean(check("December 11, 2026")), {})


class OrgLines(unittest.TestCase):
    def test_org_line_must_match_inventory(self):
        bad = "Brightline Software | Remote | Mar 2016 – May 2021"
        self.assertEqual(check(f"Technical Product Manager\n{bad}")["org line"], [bad])
        self.assertEqual(check(f"Senior Product Manager\n{HARBOR}")["org line"], [])

    def test_contact_line_is_not_an_org_line(self):
        self.assertEqual(clean(check("jordan.avery@example.com | 555-0100 | https://example.com/2019")), {})


class Technologies(unittest.TestCase):
    def test_inventory_technologies_pass(self):
        self.assertEqual(check("Built tools in C# and SQL; side project in React, TypeScript and Node.js.")
                         ["technology"], [])

    def test_unlisted_technology_is_flagged(self):
        self.assertCountEqual(check("Scaled pipelines on Kafka and Kubernetes.")["technology"], ["Kafka", "Kubernetes"])

    def test_no_partial_or_lowercase_word_matches(self):
        # "Java" must not hide inside "JavaScript"; "excel" the verb and "rust" the noun are not technologies.
        self.assertEqual(check("Wrote JavaScript.")["technology"], ["JavaScript"])
        self.assertEqual(check("I excel at discovery; no rust on these skills.")["technology"], [])
        self.assertEqual(check("Built it in Java.")["technology"], ["Java"])

    def test_stated_gaps_are_not_claims(self):
        self.assertEqual(check("No hands-on Kubernetes yet; I'm learning Kafka.")["technology"], [])


class RuledOut(unittest.TestCase):
    """Section 0 names rejected values (D2: never 2015; D3: never the older $3M), so they are in the inventory text."""

    def test_rejected_values_are_flagged(self):
        found = check("Delivered $3M annual savings at Brightline Software since 2015.")
        self.assertEqual(sorted(found["ruled out"]), ["$3M  (ruled out by D3)", "2015  (ruled out by D2)"])
        self.assertEqual(found["metric"], [])  # the plain lookup finds it, which is why this check exists

    def test_approved_values_pass(self):
        found = check("Delivered $2M annual savings; joined Brightline Software in Mar 2016.")
        self.assertEqual(clean(found), {})

    def test_a_sentence_explaining_the_decision_is_not_a_claim(self):
        self.assertEqual(check("D3: use $2M annual savings, never the older $3M forecast.")["ruled out"], [])

    def test_quoted_title_and_month_are_ruled_out(self):
        inv = ("<!-- INVENTORY START -->\n### 0. Decisions\n| # | Item | Decision |\n|---|---|---|\n"
               "| D1 | Title | **\"Senior PM\"**. The 2023 resume's \"Product Lead\" was informal; never use it. |\n"
               "| D2 | Start | **Feb 2020**. Never use Jun 2019. |\n### 1. Contact\nSources: resume 2023.\n"
               "<!-- INVENTORY END -->\n")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "career-inventory.md"
            p.write_text(inv, encoding="utf-8")
            found = cr.check_facts("As Product Lead since Jun 2019 I grew revenue. I joined in Feb 2020 (2023 review).", p)
        self.assertEqual(found["ruled out"], ["Product Lead  (ruled out by D1)", "Jun 2019  (ruled out by D2)"])


class Markdown(unittest.TestCase):
    def guard_file(self, path):
        text, allow = cr.read_document(path)
        return clean(cr.check_facts(text, INVENTORY, allow))

    def test_example_fit_brief_and_outreach_pass(self):
        self.assertEqual(self.guard_file(FIXTURES / "fit-brief.example.md"), {})
        self.assertEqual(self.guard_file(FIXTURES / "outreach.example.md"), {})

    def test_title_line_gives_company_and_role(self):
        _, allow = cr.md_text("# Acme Health — Group Product Manager, Scheduling: outreach\n")
        self.assertEqual(allow, ["Acme Health", "Group Product Manager, Scheduling"])

    def test_invented_facts_in_outreach_are_caught(self):
        raw = (FIXTURES / "outreach.example.md").read_text(encoding="utf-8")
        raw += ("\n## Follow-up\nQuick follow-up: at Stripe I was Principal Product Manager from Jan 2014, "
                "shipping Kafka pipelines that lifted revenue 73%.\n")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "Outreach.md"
            p.write_text(raw, encoding="utf-8")
            self.assertEqual(self.guard_file(p), {
                "metric": ["73%"], "employer": ["Stripe"], "title": ["Principal Product Manager"],
                "date": ["Jan 2014"], "technology": ["Kafka"]})

    def test_posting_sections_and_skip_blocks_are_not_checked(self):
        raw = ("# Acme — PM: fit brief\n## What they're really hiring for\n- Kafka at 900% scale\n"
               "## Interview prep\n<!-- fact-guard: skip -->\nPosting quotes Kafka.\n<!-- fact-guard: end -->\n"
               "Cut no-shows by 18%.\n")
        text, _ = cr.md_text(raw)
        self.assertNotIn("Kafka", text)
        self.assertIn("18%", text)

    def test_requirement_column_is_dropped_but_evidence_is_checked(self):
        raw = ("| Requirement | Best evidence |\n|---|---|\n| Kubernetes | Built it on Kafka |\n")
        text, _ = cr.md_text(raw)
        self.assertNotIn("Kubernetes", text)
        self.assertEqual(check(text)["technology"], ["Kafka"])

    def test_gap_framing_column_is_checked_but_gap_and_prep_are_not(self):
        raw = ("# Acme — PM: fit brief\n## Gaps and how to handle them\nKafka at 900% scale is asked for.\n"
               "| Gap | Severity | Honest framing or adjacent evidence | Prep before interview |\n|---|---|---|---|\n"
               "| Kubernetes | moderate | Ran Kafka for 2,000 merchants | Read the Kubernetes basics |\n")
        text, _ = cr.md_text(raw)
        self.assertNotIn("Kubernetes", text)
        self.assertNotIn("900%", text)
        found = check(text)
        self.assertEqual((found["metric"], found["technology"]), (["2,000"], ["Kafka"]))

    def test_ask_duration_is_not_a_metric(self):
        self.assertEqual(check("Could we find 15\nminutes for a call?")["metric"], [])
        self.assertEqual(check("Would you have 15 minutes next week?")["metric"], [])
        self.assertEqual(check("Cut onboarding to 15 minutes.")["metric"], ["15"])


class EndToEnd(unittest.TestCase):
    def test_example_resume_passes_every_check(self):
        try:
            import docx  # noqa: F401
        except ImportError:
            self.skipTest("python-docx not installed")
        import build_docx
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "sample.docx"
            build_docx.main([str(SKILL / "templates" / "resume-spec.example.json"), str(out),
                             "--profile", str(SKILL / "templates" / "profile.example.json")])
            text, allow = cr.read_document(out)
            self.assertEqual(clean(cr.check_facts(text, INVENTORY, allow)), {})
            tampered = text.replace("Technical Product Manager", "Senior Product Manager")
            self.assertEqual(len(cr.check_facts(tampered, INVENTORY)["title"]), 1)


if __name__ == "__main__":
    unittest.main()
