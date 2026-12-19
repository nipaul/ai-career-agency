"""Tests for the setup-inventory validator. Run from the repo root:  python -m unittest discover -s tests -v"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "setup-inventory"
sys.path.insert(0, str(SKILL / "scripts"))

import check_inventory as ci  # noqa: E402

EXAMPLE = (SKILL / "templates" / "career-inventory.example.md").read_text(encoding="utf-8")
REPLACE = {"Jordan Avery": "Sam Rivera", "jordan.avery": "sam.rivera", "jordan-avery": "sam-rivera",
           "Harbor Health Systems": "Northwind Clinics", "Harbor Health": "Northwind",
           "Brightline Software": "Lumen Labs", "Brightline": "Lumen", "Cedar & Co": "Orchard Group"}
GOOD_PROFILE = {"name": "Sam Rivera", "contact": [{"label": "Email", "text": "sam@mail.test", "url": "mailto:sam@mail.test"}],
                "jobs_folder": "~/Jobs"}


def own_inventory():
    text = EXAMPLE
    for a, b in REPLACE.items():
        text = text.replace(a, b)
    return text


def run(raw):
    return ci.check_inventory(raw)


class Inventory(unittest.TestCase):
    def test_example_structure_is_valid_but_flagged_as_example(self):
        errors, _, facts = run(EXAMPLE)
        self.assertEqual(len(errors), 1)
        self.assertIn("fictional example data", errors[0])
        self.assertEqual(facts["roles"], 3)

    def test_inventory_with_own_data_passes(self):
        errors, warnings, facts = run(own_inventory())
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual((facts["roles"], facts["decisions"]), (3, 5))

    def test_missing_markers(self):
        raw = own_inventory().replace("<!-- INVENTORY START -->", "").replace("<!-- INVENTORY END -->", "")
        self.assertTrue(any("markers" in e for e in run(raw)[0]))

    def test_placeholders_are_errors_with_line_numbers(self):
        raw = own_inventory().replace("**18%**", "**XX%**").replace("**120,000**", "TODO")
        errs = [e for e in run(raw)[0] if "placeholder" in e]
        self.assertEqual(len(errs), 2)
        self.assertTrue(all(e.startswith("line ") for e in errs))

    def test_role_without_org_line_is_an_error(self):
        raw = own_inventory().replace("- Org line: `Northwind Clinics | Full-time | Portland, OR, USA | Jun 2021 – Present`", "")
        self.assertTrue(any("no Org line" in e for e in run(raw)[0]))

    def test_org_line_needs_a_date_range(self):
        raw = own_inventory().replace("Orchard Group | Austin, TX | 2010 – 2016", "Orchard Group | Austin, TX")
        self.assertTrue(any("date range" in e for e in run(raw)[0]))

    def test_end_before_start(self):
        raw = own_inventory().replace("Mar 2016 – May 2021", "May 2021 – Mar 2016")
        self.assertTrue(any("end date is before" in e for e in run(raw)[0]))

    def test_undefined_and_duplicate_decisions(self):
        raw = own_inventory().replace("(D1)", "(D9)")
        self.assertTrue(any("D9" in e for e in run(raw)[0]))
        raw = own_inventory().replace("| D2 |", "| D1 |")
        self.assertTrue(any("duplicate decision ids" in e for e in run(raw)[0]))

    def test_missing_decisions_section(self):
        raw = own_inventory().replace("### 0. Decisions", "### Decisions")
        self.assertTrue(any("Decisions" in e for e in run(raw)[0]))

    def test_no_roles(self):
        raw = own_inventory().replace("#### ", "##### ")
        self.assertTrue(any("no roles" in e for e in run(raw)[0]))

    def test_untagged_or_unlisted_tags_warn(self):
        raw = own_inventory().replace("[GROW][AI] Launched", "[ZZZ] Launched")
        self.assertTrue(any("ZZZ" in w for w in run(raw)[1]))

    def test_role_without_numbers_warns(self):
        raw = own_inventory().replace("**200+**", "many")
        self.assertTrue(any("no bullet has a number" in w for w in run(raw)[1]))


class Profile(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(ci.check_profile(json.dumps(GOOD_PROFILE)), ([], []))

    def test_invalid_json_and_missing_fields(self):
        self.assertTrue(ci.check_profile("{nope")[0])
        errs, _ = ci.check_profile(json.dumps({"name": " ", "contact": []}))
        self.assertEqual(len(errs), 2)

    def test_example_profile_is_flagged_and_missing_folder_warns(self):
        errs, _ = ci.check_profile((SKILL / "templates" / "profile.example.json").read_text(encoding="utf-8"))
        self.assertTrue(any("fictional" in e for e in errs))
        _, warns = ci.check_profile(json.dumps({k: v for k, v in GOOD_PROFILE.items() if k != "jobs_folder"}))
        self.assertTrue(any("jobs_folder" in w for w in warns))


    def test_partly_edited_example_profile_is_still_flagged(self):
        edited = dict(GOOD_PROFILE, contact=[{"label": "Email", "text": "jordan.avery@example.com", "url": None}])
        self.assertTrue(any("fictional" in e for e in ci.check_profile(json.dumps(edited))[0]))
        renamed_only = {"name": "Jordan Avery", "contact": GOOD_PROFILE["contact"]}
        self.assertTrue(any("fictional" in e for e in ci.check_profile(json.dumps(renamed_only))[0]))

    def test_real_address_that_resembles_the_example_is_not_flagged(self):
        own = dict(GOOD_PROFILE, contact=[{"label": "Email", "text": "sam@example.com.au", "url": None},
                                          {"label": "Site", "text": "notexample.com", "url": None}])
        self.assertEqual(ci.check_profile(json.dumps(own)), ([], []))


class Cli(unittest.TestCase):
    def run_cli(self, inventory, profile):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "career-inventory.md").write_text(inventory, encoding="utf-8")
            if profile is not None:
                (Path(d) / "profile.json").write_text(json.dumps(profile), encoding="utf-8")
            return subprocess.run([sys.executable, str(SKILL / "scripts" / "check_inventory.py"),
                                   "--inventory", str(Path(d) / "career-inventory.md")], capture_output=True, text=True)

    def test_ready(self):
        r = self.run_cli(own_inventory(), GOOD_PROFILE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("READY", r.stdout)

    def test_missing_profile_blocks(self):
        r = self.run_cli(own_inventory(), None)
        self.assertEqual(r.returncode, 1)
        self.assertIn("profile.json not found", r.stdout)

    def test_lists_values_the_decisions_rule_out(self):
        r = self.run_cli(own_inventory(), GOOD_PROFILE)
        self.assertIn("RULED OUT: the fact guard will reject 2015 (D2); $3M (D3)", r.stdout)

    def test_example_blocks(self):
        self.assertEqual(self.run_cli(EXAMPLE, GOOD_PROFILE).returncode, 1)


if __name__ == "__main__":
    unittest.main()
