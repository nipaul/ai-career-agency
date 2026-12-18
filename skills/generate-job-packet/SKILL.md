---
name: generate-job-packet
description: "Generates the full job packet for a posting by chaining the check-fit, generate-resume, write-cover-letter and outreach-blurbs skills: a scored fit brief (HTML), tailored resume, cover letter, outreach messages and interview prep stories. Use whenever the user shares a job description or posting URL and wants everything for the application and the interview at once."
---

# Generate job packet

This is a thin orchestrator. It holds no logic of its own; each step is a separate skill with its own instructions.
Use the individual skills when the user wants only one outcome.

The packet for one posting holds, all in one folder:

| Piece | File | Made by |
|---|---|---|
| Fit score, gaps, keyword coverage, interview stories | `Fit Brief.html` (and `Fit Brief.md` on request) | `check-fit` |
| Resume | `.docx` + `.pdf` | `generate-resume` |
| Cover letter | `.docx` + `.pdf` | `write-cover-letter` |
| Outreach messages | `Outreach.md` | `outreach-blurbs` |

Switches (anywhere in the user's message, alone or combined; plain words work too):

| Switch | Runs |
|---|---|
| (none) or `all` | `check-fit`, then `generate-resume`, then `write-cover-letter`, then `outreach-blurbs` |
| `fit` | `check-fit` only |
| `r` | `generate-resume`, resume only |
| `cl` | `write-cover-letter` only |
| `out` | `outreach-blurbs` only |
| `md` | Also keep `Fit Brief.md` next to `Fit Brief.html` (otherwise only the HTML is kept) |

## Steps

1. Invoke the `check-fit` skill. It finds the user's data, checks the posting, and writes the fit brief
   (`Fit Brief.html`, plus `Fit Brief.md` if the user asked for it) and `keywords.json` in the posting folder.
   Show the fit score and verdict. If the recommendation is "skip", or the score is below 60 (Stretch), say so
   and ask whether to continue before spending effort on documents.
2. Invoke `generate-resume`. It reuses the posting folder, `keywords.json` and the fit brief.
3. Invoke `write-cover-letter`. It reuses the resume's lead proof point and title, and the fit brief's gaps.
4. Invoke `outreach-blurbs`. It reuses the same folder and the same proof point as the resume and letter.
5. Finish with one chat summary: the fit score and verdict, posting problems, the 2–3 main gaps, and where the
   files are.

All four skills share one posting folder and never overwrite existing files (they add `v2`, `v3`).
