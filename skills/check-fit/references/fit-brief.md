# Fit & gap brief

Uses the same facts as the career inventory, and nothing new.

## Output format

- **`Fit Brief.html` is the default deliverable**: one self-contained page with the score card on top. Build it
  from the markdown draft with `scripts/render_brief.py`.
- **`Fit Brief.md` is kept alongside only when the user asks for it** ("also give me the markdown", "md", "both").
  Otherwise write the draft, check it, render it, and delete the .md (`--drop-md`).
- Either way the facts are checked on the markdown draft before it is rendered.

## Fit score (0-100)

The score goes at the very top, above the narrative. It is built from five visible components so the user can see
where points were lost. Never add points for a gap, and never round a partial match up.

| Component | Max | How to score it |
|---|---|---|
| Top outcomes covered | 40 | The posting's top 5 outcomes, 8 points each: strong inventory evidence 8, partial or adjacent 4, none 0 |
| Must-have keywords | 25 | 25 x the must-have coverage %, rounded to a whole number |
| Level and years | 15 | Seniority, scope and team size: matches 15, one level off 10, two or more levels off 5 |
| Domain and industry | 10 | Same domain 10, adjacent 6, unrelated 2 |
| Nice-to-have keywords | 10 | 10 x the nice-to-have coverage %, rounded to a whole number |

- **Blocker cap.** If the posting makes something mandatory that the inventory plainly can't meet (a required
  degree, a security clearance, work authorization or a licence), cap the total at 59 and say what the blocker is
  on the `Blockers` line. Without a blocker the total is the sum of the components.
- **Label from the number:** 80 and above is Strong, 60-79 is Good, below 60 is Stretch.
- **Recommendation** follows the score, not the other way round: Strong, apply (cold, or with a note to the hiring
  manager); Good, apply, ideally with a referral; Stretch, apply only with a referral and a clear plan for the
  gaps, or skip.
- `scripts/render_brief.py` checks that the components add up, the cap and the label are right, and refuses to
  write the HTML if they aren't.

## Template (`Fit Brief.md`; the chat reply repeats the score line and recommendation)

Purpose: the candidate reads this before applying and before the interview. Be candid; it is for them, not the
employer. The score block sits inside the fact-guard skip markers because its numbers are scores, not claims about
the candidate; everything else is checked.

```
# <Company> — <Role>: fit brief
<!-- fact-guard: skip -->
**Fit score: <N>/100 (<Strong / Good / Stretch>)**
| Component | Score | Max | Basis |
|---|---|---|---|
| Top outcomes covered | 28 | 40 | 4 of 5 outcomes have strong evidence, 1 partial |
| Must-have keywords | 21 | 25 | 83% coverage |
| Level and years | 12 | 15 | One level above the current title |
| Domain and industry | 8 | 10 | Adjacent domain |
| Nice-to-have keywords | 5 | 10 | 50% coverage |
**Blockers:** none
<!-- fact-guard: end -->
**Why:** one sentence. **Recommendation:** apply cold / apply with referral / direct note to the hiring manager / skip.
**Posting status:** date posted, and whether it's still open or truncated (if you checked).
**Archetype & length used:** <e.g. Technical PM, 2 pages>   **Role framing:** <which roles led, and how any required role-summary lines were worded>

## What they're really hiring for
3–5 bullets in plain language.

## Where the candidate is strong (evidence → requirement)
| Requirement | Best evidence | Where it appears in the resume |

## Gaps and how to handle them
| Gap | Severity (blocker / moderate / minor) | Honest framing or adjacent evidence | Prep before interview |

## Keyword coverage
Must-have X% · Nice-to-have Y% · Missing: ... (each marked "gap" or "deliberately omitted")

## Inventory decisions that mattered
Any section 0 decision that shaped this application (for example a title or figure a recruiter may ask about),
and how to explain it.

## Interview prep: 3 stories to have ready
STAR outlines drawn from the inventory, mapped to the posting's top outcomes.
```
