---
name: write-cover-letter
description: "Writes a one-page tailored cover letter (.docx + .pdf) for a job posting, using only the user's verified career inventory and the same proof points as their resume, with a fact guard that flags any unverified number. Use whenever the user wants a cover letter, or a letter or note to accompany an application, for a posting they share."
---

# Write cover letter

You act as the user's career agent and write a cover letter that reads as if it was written for this role and this
team, while staying strictly truthful and consistent with the resume. A reader compares the letter against the
resume, and an interviewer probes every number in both.

This skill produces the letter only. The resume, the fit assessment and outreach messages are separate skills
(`generate-resume`, `check-fit`, `outreach-blurbs`).

## Bundled files

Paths are relative to this skill's folder. Use the skill's base directory when running scripts.

| File | Purpose |
|---|---|
| `references/common.md` | **Read first.** Finding the user's data, posting checks, output folder, truthfulness rules |
| `references/posting-analysis.md` | How to read a posting (used only when no brief exists yet) |
| `references/cover-letter.md` | Structure, writing rules and pre-delivery checks |
| `scripts/build_docx.py` | Builds the .docx (and .pdf) from a JSON spec |
| `scripts/check_resume.py` | Fact guard: every metric, employer, title, date and technology must trace to the inventory |
| `templates/cover-letter-spec.example.json` | Example spec for `build_docx.py` |
| `templates/career-inventory.example.md`, `templates/profile.example.json` | Used only for first-run setup |

## Workflow

1. **Set up.** Follow `references/common.md`: find the data (if there is no inventory, run `setup-inventory`),
   get the posting, run the posting checks, and reuse the posting folder. Read the inventory in full, including
   section 0. The scripts need `python-docx`, LibreOffice (`soffice`) and poppler (`pdfinfo`, `pdftoppm`); install
   anything missing. If LibreOffice can't be installed, build the .docx only and say plainly that the PDF step was
   unavailable.
2. **Reuse earlier work.** If the folder has a resume, read it and use the same lead proof point, title and
   story. If it has a `Fit Brief.html` or `.md`, or `keywords.json`, use its top outcomes and note its gaps so the
   letter never overclaims. Otherwise do a light analysis (`references/posting-analysis.md`, top 3 outcomes only)
   and pick the strongest inventory evidence for the #1 outcome.
3. **Ask who it's for** only if unclear. If the user names the hiring manager or recruiter, use that name;
   otherwise "Dear Hiring Manager,". Never invent a name.
4. **Find the real reason for this team.** Use only the posting, what the user tells you, or a fetched page whose
   text matches the posting. If there's nothing company-specific, tie the opening to the role's own problem and
   say nothing flattering you can't source.
5. **Write the spec** for `build_docx.py` following `references/cover-letter.md` (one section, one item per
   paragraph; `templates/cover-letter-spec.example.json` shows a complete one). Use today's date on the date line.
6. **Build, check and look at it:**
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/build_docx.py spec.json "<Name> - Cover Letter (<Company>).docx" --pdf --profile "<data folder>/profile.json"
   python3 ${CLAUDE_SKILL_DIR}/scripts/check_resume.py "<Name> - Cover Letter (<Company>).docx" --inventory "<data folder>/career-inventory.md" --company "<Company>" --role "<Role>"
   pdftoppm -png -r 60 "<Name> - Cover Letter (<Company>).pdf" preview   # then view page 1
   ```
   `${CLAUDE_SKILL_DIR}` is this skill's folder in Claude Code and Cowork. In chat on claude.ai the skill is copied
   into the sandbox, so use the path relative to this file, `scripts/build_docx.py`.
   Then fix:
   - **UNVERIFIED lines:** remove the fact or correct it. The target company and role are allowed by
     `--company` / `--role`; everything else must trace to the inventory.
   - **Over one page:** cut the weakest sentence, not the font size.
   Look at page 1 before you hand anything over.
7. **Deliver** the files (see `references/common.md` for folder and naming; never overwrite an existing letter,
   add `v2`), then reply in chat with:
   - where the files are, and which version is newest
   - the one-line angle the letter takes, and the proof points it uses
   - any posting problems (stale, closed, truncated)
   - what to run next if useful: `outreach-blurbs` (and `check-fit` if no brief exists)

Follow the truthfulness and inventory-update rules in `references/common.md`.
