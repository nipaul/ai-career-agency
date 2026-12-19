#!/usr/bin/env python3
"""Check that a career inventory and profile are complete and in the shape the fact guard can read.

Why this exists: `check_resume.py` (the fact guard) only protects employers, titles and org lines when the
inventory follows the template. An inventory in another shape still "works" but those checks are silently skipped.
This script fails loudly instead, and also catches leftover placeholders and the fictional example data.

Usage:
    python check_inventory.py                       # finds career-inventory.md and profile.json the usual way
    python check_inventory.py --inventory path/to/career-inventory.md [--profile path/to/profile.json]
    python check_inventory.py --inventory ... --quiet   # errors and warnings only

Errors (exit code 1) mean the inventory isn't ready to use. Warnings are worth fixing but don't block.
It reads files only and never edits or sends anything. Standard library only.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_resume as cr  # noqa: E402  (a synced copy of the fact guard; shares its role parser)

PLACEHOLDER = re.compile(r"\b(?:TODO|TBD|FIXME|UNCONFIRMED|CONFIRM ME)\b|\?\?\?|\bX{2,}\s*%|\[\s*confirm[^\]]*\]|<[A-Z][A-Za-z ]+>", re.I)
EXAMPLE_MARKERS = ("Jordan Avery", "jordan.avery", "Harbor Health Systems", "Brightline Software", "Cedar & Co")
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
# Exact values from templates/profile.example.json. Compared for equality (not as substrings), so a real address
# that merely resembles them is fine.
EXAMPLE_PROFILE_VALUES = {"jordan avery", "jordan.avery@example.com", "mailto:jordan.avery@example.com", "555-0100",
                          "https://www.linkedin.com/in/jordan-avery-example", "https://github.com/jordan-avery-example"}
TAG = re.compile(r"\[([A-Za-z][A-Za-z0-9_-]*)\]")


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def inventory_body(raw):
    m = re.search(r"<!-- INVENTORY START -->(.*)<!-- INVENTORY END -->", raw, re.S)
    return (m.group(1), raw[: m.start(1)].count("\n")) if m else (None, 0)


def role_blocks(body):
    """(heading, block) for each '#### ' role."""
    parts = re.split(r"^####\s+", body, flags=re.M)
    return [(p.splitlines()[0].strip(), p) for p in parts[1:]]


def legend_tags(body):
    tags = set()
    for m in re.finditer(r"^Tags?:(.*(?:\n(?!\s*\n).*)*)", body, re.M):
        tags |= {t.upper() for t in TAG.findall(m.group(1))}
    return tags


def date_range(org_line):
    """(start, end) as comparable (year, month) tuples when the org line has a month-year range, else None."""
    found = cr.MONTH_YEAR.findall(org_line)
    if len(found) == 2:
        (m1, y1), (m2, y2) = found
        return (int(y1), MONTHS[m1[:3].lower()]), (int(y2), MONTHS[m2[:3].lower()])
    return None


def check_inventory(raw):
    """Return (errors, warnings, facts) for the text of career-inventory.md."""
    errors, warnings = [], []
    body, offset = inventory_body(raw)
    if body is None:
        errors.append("missing the <!-- INVENTORY START --> / <!-- INVENTORY END --> markers. Without them the fact "
                      "guard treats the whole file, notes and instructions included, as evidence.")
        body = raw

    for m in PLACEHOLDER.finditer(body):
        errors.append(f"line {offset + line_of(body, m.start())}: placeholder left in the inventory: {m.group(0)!r}")
    hits = [mk for mk in EXAMPLE_MARKERS if mk in body]
    if hits:
        errors.append("still contains the fictional example data (" + ", ".join(hits[:3]) + "). Replace it with your own facts.")

    if not re.search(r"^###\s+0\.?\s", body, re.M):
        errors.append("no '### 0. Decisions' section. Add it, even with an empty table: it records which fact wins when "
                      "two resumes disagree.")
    decisions = re.findall(r"^\|\s*(D\d+)\s*\|", body, re.M)
    dupes = sorted({d for d in decisions if decisions.count(d) > 1})
    if dupes:
        errors.append("duplicate decision ids: " + ", ".join(dupes))
    refs = {r for r in re.findall(r"\(?\b(D\d+)\b\)?", body) if r not in decisions}
    if refs:
        errors.append("decision(s) referenced but not defined in section 0: " + ", ".join(sorted(refs)))

    blocks = role_blocks(body)
    roles = cr.inventory_roles(body)
    if not blocks:
        errors.append("no roles found. Each role needs a '#### <Title> — <Employer>' heading, an 'Org line:' and bullets.")
    parsed = {r["org_line"] for r in roles}
    tags = legend_tags(body)
    n_bullets = n_metric_bullets = 0
    for head, block in blocks:
        org = re.search(r"Org line:\s*`([^`]+)`", block)
        if not org:
            errors.append(f"role '{head}': no Org line in backticks (Org line: `Employer | Location | Mar 2016 – May 2021`). "
                          "Without it the fact guard can't check resume role headers.")
            continue
        line = org.group(1).strip()
        if line not in parsed:
            continue
        if not cr.is_org_line(line):
            errors.append(f"role '{head}': org line needs ' | ' separators and a date range: {line!r}")
        rng = date_range(line)
        if rng and rng[1] < rng[0]:
            errors.append(f"role '{head}': the end date is before the start date: {line!r}")
        role = next(r for r in roles if r["org_line"] == line)
        if not role["titles"]:
            errors.append(f"role '{head}': no title. Use '#### <Title> — <Employer>' or a '- Title:' / '- Approved titles:' line.")
        bullets = [l for l in block.splitlines() if re.match(r"\s*-\s+\[", l)]
        if not bullets:
            warnings.append(f"role '{head}': no tagged bullets, so nothing can be selected for this role.")
        for b in bullets:
            n_bullets += 1
            if re.search(r"\d", re.sub(r"\[[^\]]*\]", "", b)):
                n_metric_bullets += 1
            lead = re.match(r"\s*-\s+((?:\[[^\]]+\]\s*)+)", b)
            used = {x.upper() for x in TAG.findall(lead.group(1))} if lead else set()
            missing = used - tags if tags else set()
            if missing:
                warnings.append(f"role '{head}': tag(s) not in the legend: {', '.join(sorted(missing))}")
                break
        if bullets and not any(re.search(r"\d", re.sub(r"\[[^\]]*\]", "", b)) for b in bullets):
            warnings.append(f"role '{head}': no bullet has a number. Add a verified metric if you have one.")
    if blocks and not tags:
        warnings.append("no 'Tags:' legend in section 2. Tags help the agent scan bullets quickly.")
    for num, label in (("1", "Contact & identity"), ("5", "Skills")):
        if not re.search(rf"^###\s+{num}\.?\s", body, re.M):
            warnings.append(f"no '### {num}. {label}' section.")
    facts = {"roles": len(blocks), "decisions": len(decisions), "bullets": n_bullets, "bullets_with_numbers": n_metric_bullets}
    return errors, warnings, facts


def check_profile(raw):
    """Return (errors, warnings) for the text of profile.json."""
    errors, warnings = [], []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return [f"profile.json is not valid JSON: {e}"], []
    if not isinstance(data, dict):
        return ["profile.json must be a JSON object"], []
    if not str(data.get("name", "")).strip():
        errors.append("profile.json needs a non-empty \"name\"")
    contact = data.get("contact")
    if not isinstance(contact, list) or not contact:
        errors.append("profile.json needs a \"contact\" list, for example [{\"label\": \"Email\", \"text\": \"you@host.com\", \"url\": \"mailto:you@host.com\"}]")
    else:
        for i, c in enumerate(contact):
            if not isinstance(c, dict) or not str(c.get("text", "")).strip():
                errors.append(f"contact entry {i + 1} needs a \"text\" value")
    values = [data.get("name")] + [v for c in (contact if isinstance(contact, list) else []) if isinstance(c, dict)
                                    for v in (c.get("text"), c.get("url"))]
    if any(str(v).strip().lower() in EXAMPLE_PROFILE_VALUES for v in values if v):
        errors.append("profile.json still contains the fictional example name or contact details")
    if not str(data.get("jobs_folder", "")).strip():
        warnings.append("no \"jobs_folder\": the agent will ask where to save applications on every run")
    return errors, warnings


def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


def main():
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
        return 0
    inv_path = Path(cr.find_inventory(arg("--inventory")))
    errors, warnings, facts = check_inventory(inv_path.read_text(encoding="utf-8"))
    prof = Path(arg("--profile")) if arg("--profile") else inv_path.with_name("profile.json")
    if prof.exists():
        pe, pw = check_profile(prof.read_text(encoding="utf-8"))
        errors += [f"profile.json: {e}" if not e.startswith("profile.json") else e for e in pe]
        warnings += pw
    else:
        errors.append(f"profile.json not found next to the inventory ({prof}). Pass --profile <path> or create it.")
    print(f"INVENTORY: {inv_path}")
    for e in errors:
        print(f"  ERROR: {e}")
    for w in warnings:
        print(f"  WARN:  {w}")
    if "--quiet" not in sys.argv:
        print(f"SUMMARY: {facts['roles']} roles, {facts['bullets']} bullets "
              f"({facts['bullets_with_numbers']} with numbers), {facts['decisions']} decisions, "
              f"{len(errors)} errors, {len(warnings)} warnings")
    # Values a decision rules out ("never use the older $3M"). Listing them lets the user confirm each rejected
    # figure, title or date is really blocked: a decision that doesn't say "never" (or "not", "instead of") isn't.
    blocked = cr.ruled_out(cr.inventory_text(inv_path))
    if blocked and "--quiet" not in sys.argv:
        print("RULED OUT: the fact guard will reject " + "; ".join(
            f"{shown} ({did})" for did, shown in sorted(blocked.values())))
    if not errors:
        print("READY: the fact guard can read this inventory" + (" (fix the warnings when you can)" if warnings else ""))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
