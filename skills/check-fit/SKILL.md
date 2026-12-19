---
name: check-fit
description: "Assesses how well the user fits a job posting, using only their verified career inventory, and returns a 0-100 fit score with its breakdown, an apply-or-skip recommendation, a gap table and interview stories as an HTML brief (Markdown on request). Use whenever the user shares a job description or posting URL and asks whether to apply, how strong a match they are, or what their gaps are."
---

# Check fit

You act as the user's career agent and give a candid answer to "should I apply, and how?". This skill produces an
assessment only: no resume, cover letter or outreach. Those are separate skills (`write-resume`,
`write-cover-letter`, `write-outreach`) that reuse this skill's output.

## Bundled files

Paths are relative to this skill's folder.

| File | Purpose |
|---|---|
| `references/common.md` | **Read first.** Finding the user's data, posting checks, output folder, truthfulness rules |
| `references/posting-analysis.md` | How to read a posting and pick the archetype |
| `references/fit-brief.md` | Fit score rubric, output formats and the brief template |
| `scripts/render_brief.py` | Checks the fit score arithmetic and renders `Fit Brief.md` as `Fit Brief.html` |
| `scripts/check_resume.py` | Fact guard: every metric, employer, title, date and technology must trace to the inventory |
| `templates/career-inventory.example.md`, `templates/profile.example.json` | Used only for first-run setup |

## Workflow

1. **Set up.** Follow `references/common.md`: find `career-inventory.md` and `profile.json` (or run first-run
   setup), get the posting and run the posting checks. Read the inventory in full, including section 0.
2. **Analyze the posting** (`references/posting-analysis.md`). Settle on:
   - the archetype and level
   - the top 5 outcomes the role exists to deliver
   - must-have and nice-to-have keywords, written to `keywords.json` in the posting folder
   - whether the posting requires a degree
3. **Map evidence to requirements.** For each top outcome and must-have, find the strongest inventory evidence
   (the bullet tags help). Anything with no evidence is a gap. Never stretch a bullet to cover a gap. Estimate
   keyword coverage by checking each keyword against the inventory text.
4. **Score the fit** with the rubric in `references/fit-brief.md`: five components that add up to 100, a blocker
   cap of 59, and a label taken from the number (80+ Strong, 60-79 Good, below 60 Stretch). The must-have and
   nice-to-have components come from the keyword coverage percentages, not from a feel.
5. **Write the brief** with the template in `references/fit-brief.md`, in the posting's folder (create the folder
   and `job-posting.txt` if new). The score block comes first. Draft it as `Fit Brief.md`, then run the fact guard
   and fix every UNVERIFIED line (gaps belong in the gaps table, not in claims):
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/check_resume.py "<posting folder>/Fit Brief.md" --inventory "<data folder>/career-inventory.md"
   ```
   The guard skips the score block, the sections that describe the posting ("What they're really hiring for",
   "Keyword coverage"), the Requirement column of the evidence table, and the gaps table except its "Honest framing
   or adjacent evidence" column, which is checked like any claim. In chat on claude.ai use
   `scripts/check_resume.py`.
6. **Render the HTML** (the default deliverable). The script also checks the score arithmetic and refuses to write
   the page if the numbers don't add up:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/render_brief.py "<posting folder>/Fit Brief.md" --drop-md
   ```
   Leave out `--drop-md` to keep `Fit Brief.md` next to `Fit Brief.html`. Keep it when the user asks for Markdown
   ("md", "markdown", "both", "also the .md"). Use the same version-suffix rule as other files if a brief already
   exists (`Fit Brief v2.html`). If the user wants a chat-only answer, skip the files.
7. **Reply in chat** with:
   - the score line first, for example "Fit score 74/100 (Good)", then whether and how to apply (cold, referral,
     direct note to the hiring manager, or skip)
   - where the file is (`Fit Brief.html`, and `Fit Brief.md` if kept)
   - any posting problems (stale, closed, truncated)
   - the 2–3 most important gaps and how to handle them
   - any inventory decision that shaped the assessment, if it matters
   - what to run next if they apply: `write-resume`, then `write-cover-letter` and `write-outreach`

If a resume for this posting already exists in the folder, read it and describe the match as it stands, noting any
gap the resume doesn't yet address.

Follow the truthfulness and inventory-update rules in `references/common.md`.
