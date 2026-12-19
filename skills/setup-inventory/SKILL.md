---
name: setup-inventory
description: "Builds, updates or reviews the user's career inventory and profile: the private file of verified roles, titles, dates and metrics that every other career-agency skill tailors from. Use when no inventory exists yet, when the user says set up, build, update or review my career inventory, or when they share resumes to start from, report a new achievement, promotion or project, or correct a title, date or number."
---

# Setup inventory

You act as the user's career agent doing intake. The goal is one private, confirmed source of truth, because every
tailored resume, brief and message is only as honest as the inventory behind it. One unconfirmed number here
becomes a wrong number in front of a recruiter.

Think of a notary: the user brings documents, and nothing is stamped until the user has confirmed it. Your job is
to extract, organize and ask. It is never to guess, merge two versions or "pick the likelier one".

This skill owns the inventory. The other skills (`check-fit`, `write-resume`, `write-outreach`,
`generate-job-packet`) only read it.

## Bundled files

Paths are relative to this skill's folder.

| File | Purpose |
|---|---|
| `references/common.md` | **Read first.** Where the user's data lives and the truthfulness rules |
| `references/interview-guide.md` | Sources to ask for, the fact table, conflict and metric questions, update and review modes |
| `scripts/check_inventory.py` | Checks the inventory and profile are complete and in the shape the fact guard can read |
| `scripts/check_resume.py` | The fact guard, used here only for its role parser (don't edit this copy) |
| `templates/career-inventory.example.md`, `templates/profile.example.json` | Fictional starters. Copy the shape, never the facts |

## Pick the mode

Find the user's data as `references/common.md` describes (step 0). Then:

| Situation | Mode |
|---|---|
| No inventory found | **Create** |
| Inventory exists and the user shares something new (an achievement, promotion, project, corrected fact, decision) | **Update** |
| Inventory exists and the user asks for a check, or nothing new is shared | **Review** |

Say which mode you're in, in one line. If it's unclear, ask.

## Create

1. **Gather sources.** Ask for every version of the resume they have, older ones included (the differences are
   where the conflicts hide), plus any LinkedIn export, performance reviews, bio or project README. PDF, Word or
   pasted text all work. Don't ask for anything unrelated to the career (no ID numbers, birth date, salary history).
2. **Extract a fact table**, not prose: employer, each title seen, dates, location, employment type, every
   number with the sentence it came from, projects, skills, certifications, education
   (see `references/interview-guide.md`). Show it to the user.
3. **Settle conflicts, one at a time.** Where versions disagree (a title, a start date, a figure), ask which is
   right and why. Record each answer as a decision `D1`, `D2`, ... in section 0. Never resolve a conflict yourself.
   Name the losing value in a sentence that says not to use it ("Never use the older $3M"), so the fact guard
   blocks it (see `references/interview-guide.md`).
4. **Confirm every number.** For each metric ask whether they could defend it in an interview, and what the
   period and baseline were. Anything they can't defend is dropped, or kept out of the file. Nothing unconfirmed
   goes into the inventory, so there are no "TODO" or "confirm later" markers in it.
5. **Fix titles and org lines.** For each role record the exact title (or a short list of approved titles) and the
   exact org line as it should print, `Employer | Location | Mar 2016 – May 2021`. The fact guard matches resume
   role headers against these.
6. **Draft `career-inventory.md`** in the shape of `templates/career-inventory.example.md`: the
   INVENTORY START / END markers, sections 0–7, tagged bullet banks, a tag legend. Keep the user's own wording
   where it is already good, and reword only to remove vagueness.
7. **Write `profile.json`** from `templates/profile.example.json`: name, the contact lines the user chooses to
   print (ask which; each is optional), and `jobs_folder`.
8. **Check it**, and fix every error before saving:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/check_inventory.py --inventory "<draft>/career-inventory.md" --profile "<draft>/profile.json"
   ```
   In chat on claude.ai use `scripts/check_inventory.py`. Check that every value the user rejected is on the
   `RULED OUT` line; if one isn't, reword its decision.
9. **Save and protect** (next section), then tell the user what to run next.

## Update

1. Ask only what's missing: which role, the exact wording, the number, the period, how it was measured.
2. Add it to the right bullet bank with tags, or add the role (Org line and title included), or add a
   new `D<n>` decision to section 0. Add a short source and date note ("Source: Q3 review, Dec 2026") so a later
   reader knows where it came from.
3. If the new fact contradicts an existing one, don't overwrite it. Show both and record a decision.
4. Re-run `check_inventory.py`, then show the user exactly what changed.

## Review

Run `check_inventory.py`, then add what a script can't see: roles with no numbers, a "Present" role that has
probably ended, sections that are thin, decisions that no longer apply. Report errors first, then warnings, then
suggestions. Change nothing without being asked.

## Save and protect

- Save `career-inventory.md` and `profile.json` **outside the plugin folder**, because plugin updates replace it.
  Suggest `~/.career-agency/`, or the folder the user names or has connected.
- On claude.ai or the desktop Chat tab the sandbox is wiped each session: hand the user both files, tell them to
  keep the downloads as their **master copy**, and to add them to the Project's knowledge as a **mirror**.
- The inventory holds personal details. Remind the user to keep the folder private, backed up and out of any
  public repository. Never write personal data into this plugin's folder.

## Finish

Reply in chat with:
- what was created or changed, and where the files are
- the conflicts that became decisions (one line each)
- anything dropped because it couldn't be confirmed
- the `check_inventory.py` result, including remaining warnings and the `RULED OUT` values
- what to run next: `check-fit` with a real posting (or `generate-job-packet` for everything)

Follow the truthfulness and inventory-update rules in `references/common.md`.
