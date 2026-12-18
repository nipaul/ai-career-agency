"""Tests for the write-cover-letter skill: the example spec builds, follows its own length rule and passes the fact
guard. Run from the repo root:  python -m unittest discover -s tests -v"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "write-cover-letter"
sys.path.insert(0, str(SKILL / "scripts"))

import check_resume as cr  # noqa: E402

try:
    import build_docx as bd  # noqa: E402
except ImportError:  # python-docx missing
    bd = None

SPEC = SKILL / "templates" / "cover-letter-spec.example.json"
INVENTORY = SKILL / "templates" / "career-inventory.example.md"
PROFILE = SKILL / "templates" / "profile.example.json"


def body_words(spec):
    items = spec["sections"][0]["items"]
    paras = [i for i in items if not i.startswith(("Dear ", "Sincerely")) and i != items[0] and i != items[-1]]
    return sum(len(p.split()) for p in paras)


class Spec(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads(SPEC.read_text(encoding="utf-8"))

    def test_is_a_single_untitled_paragraph_section(self):
        self.assertEqual(len(self.spec["sections"]), 1)
        self.assertIsNone(self.spec["sections"][0]["title"])
        self.assertEqual(self.spec["sections"][0]["type"], "paragraphs")

    def test_body_follows_the_length_rule(self):
        self.assertTrue(250 <= body_words(self.spec) <= 350, body_words(self.spec))

    def test_has_greeting_and_sign_off(self):
        items = self.spec["sections"][0]["items"]
        self.assertTrue(any(i.startswith("Dear ") for i in items))
        self.assertEqual(items[-2], "Sincerely,")

    def test_fact_guard_passes_with_target_company_and_role(self):
        text = "\n".join(self.spec["sections"][0]["items"]).replace("**", "")
        found = cr.check_facts(text, INVENTORY, ["Acme Health", "Group Product Manager, Scheduling"])
        self.assertEqual({k: v for k, v in found.items() if v}, {})

    def test_fact_guard_flags_the_target_company_without_allowance(self):
        text = "\n".join(self.spec["sections"][0]["items"]).replace("**", "")
        self.assertTrue(cr.check_facts(text, INVENTORY, [])["employer"])

    def test_invented_number_is_caught(self):
        found = cr.check_facts("I grew revenue 73% at Harbor Health Systems.", INVENTORY, [])
        self.assertTrue(found["metric"])


@unittest.skipIf(bd is None, "python-docx not installed")
class Build(unittest.TestCase):
    def test_letter_builds_and_round_trips_through_the_guard(self):
        spec = json.loads(SPEC.read_text(encoding="utf-8"))
        profile = bd.find_profile(str(PROFILE))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "Jordan Avery - Cover Letter (Acme Health).docx"
            built = Path(bd.build(spec, str(out), profile))
            self.assertTrue(built.is_file())
            text = cr.doc_text(built)
            self.assertIn("Dear Hiring Manager", text)
            found = cr.check_facts(text, INVENTORY, ["Acme Health", "Group Product Manager, Scheduling"])
            self.assertEqual({k: v for k, v in found.items() if v}, {})


class Split(unittest.TestCase):
    def test_resume_skill_no_longer_owns_the_cover_letter(self):
        text = (ROOT / "skills" / "generate-resume" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("references/cover-letter.md", text)
        self.assertFalse((ROOT / "skills" / "generate-resume" / "references" / "cover-letter.md").exists())

    def test_packet_runs_the_letter_skill(self):
        text = (ROOT / "skills" / "generate-job-packet" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`write-cover-letter`", text)


if __name__ == "__main__":
    unittest.main()
