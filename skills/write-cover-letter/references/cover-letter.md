# Cover letter

Write it after the resume is final (or at least after the proof points are chosen), so the story is consistent.
Same facts as the resume, and nothing new. A cover letter adds the one thing a resume can't: why *this* role and
*this* team, in the candidate's own voice.

## Template (`.docx` + `.pdf`, built with `scripts/build_docx.py`)

- Under one page; 3–4 short paragraphs, about 250–350 words. Use `"contact": true` in the header, then a date line,
  the greeting, body paragraphs, and "Sincerely," followed by the candidate's name (from `profile.json`).
- **Greeting:** the hiring manager's or recruiter's name if the user gave one, otherwise "Dear Hiring Manager,".
  Never invent a name, and never write "To whom it may concern".
- **P1: the role, the company, and one specific reason this team.** The reason must come from the posting, from
  something the user told you, or from a page you fetched whose text matches the posting. If you have none, tie
  the reason to the role's own problem ("owning scheduling across a clinic network") and leave company flattery
  out. Never invent a company fact, a product detail, a mission quote or a news item.
- **P2: the strongest proof for the role's #1 outcome, with a number.** Use the same proof point the resume and
  outreach lead with.
- **P3: second proof for the #2 outcome, plus hands-on evidence if relevant** (a personal project may be named here;
  check the inventory's decisions for how).
- **P4: short close:** what they would start on in the first months (a plan, not a claim of results), and an
  invitation to talk.
- Spec: a single section `{"title": null, "type": "paragraphs", "items": [...]}`, one item per line or paragraph
  (date, greeting, body paragraphs, closing, name). See `templates/cover-letter-spec.example.json`. Bold nothing,
  or at most one phrase.

## Writing rules

- **Don't restate the resume.** Pick two or three facts and say what they mean for this role.
- **Gaps stay out unless the posting makes them a blocker.** Don't apologize and don't stretch. If the posting
  requires something the inventory lacks, mention it only when the user wants to address it, and frame it with
  adjacent real evidence.
- **Keywords appear naturally**, in the sentences that earn them. Don't list them.
- **Numbers and claims come from the inventory only**, rounded down or omitted if in doubt. The posting's own
  numbers (for example "250 clinics") describe the employer, not the candidate: keep them out unless the
  inventory has the same figure.
- **Tone:** direct and specific, first person, no filler openers ("I am writing to express my interest").
- **Closing ask:** one clear, small ask, such as a short conversation.

## Checks before delivering

1. Run the fact guard with the target company and role allowed:
   `python3 scripts/check_resume.py "<letter>.docx" --inventory "<data folder>/career-inventory.md" --company "<Company>" --role "<Role>"`
2. Confirm the PDF is one page, and look at page 1.
3. Confirm the proof points match the resume's, and the title matches the inventory's title for the current role.
