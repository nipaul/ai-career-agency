# Interview guide for building and updating the inventory

How to turn a pile of resumes into a confirmed inventory without inventing or resolving anything yourself.

## 1. Sources to ask for

Ask once, in one message, and say why older versions matter ("two versions that disagree show me what to confirm").

- Every resume version, most recent first
- LinkedIn export or profile text
- Performance reviews, promotion write-ups, recommendations (these are the best source for section 7)
- Project READMEs or a portfolio page, for personal projects
- Certificates and education details

If the user has only one resume, that's fine; the confirmation step does the rest.

## 2. The fact table

Before drafting anything, extract and show a table like this and let the user correct it. One row per fact.

| Type | Fact | Seen in | Confirm? |
|---|---|---|---|
| Role | Senior Product Manager, Harbor Health Systems, Jun 2021 – Present | Resume 2025, 2026 | |
| Title variant | "Product Owner" for the same role | Resume 2024 | conflict |
| Date | Brightline start: Mar 2016 / 2015 | Resumes 2026 / 2021 | conflict |
| Metric | No-shows down 18% across 40 clinics | Resume 2026 | |
| Metric | Savings $2M / $3M | 2026 / 2024 | conflict |

Rules:
- Quote the number with its original wording and period. Never change units or round up.
- Mark every disagreement `conflict`. Never pick a side.
- Keep clients and customers out of the file unless the user says the name is public. Personal projects are
  welcome; describe client work generically.

## 3. Conflict questions (one at a time)

For each conflict, show both versions and where each came from, then ask:

> Resume 2021 says Brightline started in 2015 and the 2026 resume says Mar 2016. Which is correct, and should
> I always use that one? (I'll record it as a decision so every future document follows it.)

Record the answer in section 0:

`| D2 | Brightline start date | **Mar 2016**. Never use the 2015 date from the old consulting version. |`

Write the rejected value in a sentence that says not to use it ("Never use ...", "not ...", "instead of ...").
The inventory then contains the rejected value, and that wording is how the fact guard knows to block it rather
than accept it as fact. `check_inventory.py` lists every value it will block on its `RULED OUT` line; if a
rejected value is missing there, reword the decision.

A decision can also be a rule about wording, such as a title that must always be paired with a second role, or a
figure the user refuses to state ("don't state a total-years figure"). Ask whether any such rule exists.

## 4. Metric questions

For every number, ask these three, and stop at the first "no":

1. Could you explain it to an interviewer who asks how you measured it?
2. What was the period, and what was the baseline? ("cut no-shows by 18% within two quarters")
3. Was it yours, your team's, or the company's? (Say "led a team that..." only when that is true.)

If the answer to 1 is no, leave the number out. A bullet without a number is better than a number that won't
survive a question. Offer to keep the achievement as a plain statement.

Quantities that make a claim count too: team sizes, number of clinics, users, integrations, headcount.

## 5. Titles and org lines

For each role, ask what title printed on the official offer or HR system, and whether any other title may be used.
Write:

```
#### 2.1 Senior Product Manager — Harbor Health Systems
- Title: **"Senior Product Manager"** (D1).
- Org line: `Harbor Health Systems | Full-time | Portland, OR, USA | Jun 2021 – Present`
```

or, with a short list of allowed variants:

```
- Approved titles: "Technical Product Manager"; "Product Manager, Platform"
```

The `#### <Title> — <Employer>` heading, the `Org line:` in backticks and quoted titles are what the fact guard reads.
Keep to that shape. Use month and year for every date.

## 6. Writing bullets

- Start with a tag in brackets (`[GROW]`, `[DATA]`) so bullets can be scanned. Invent tags that fit the user's
  work and list them in the legend in section 2.
- One fact per bullet where possible, so later skills can select and trim.
- Keep the user's own vocabulary. Don't add tools, methods or outcomes they didn't mention.
- Put pre-approved summary lines in section 3 only if the user approves each one.

## 7. Profile

`profile.json`: `name`, a `contact` list (each item `label`, `text`, `url` or `null`), and `jobs_folder`.
Ask which contact details to print and don't include any the user hasn't chosen. Never ask for a home address.

## 8. Update mode: prompts that work

- "Add: led the checkout redesign, conversion up 12%" → ask for the role, the period, the baseline, and whether it's theirs or the team's.
- "I got promoted to Director in March" → new title, new org line (Mar 2026 – Present), end date of the old role, and which title earlier resumes should keep using.
- "The date on my old resume is wrong" → a conflict: ask which is right and record a decision, don't just overwrite.

Always show the exact lines you changed afterwards.

## 9. Review mode: what to look for

Beyond the script's errors and warnings:
- A role marked "Present" that the user may have left
- Roles with no numbers, or bullets that all say the same thing
- Decisions that no longer apply
- Skills the inventory lists but no bullet supports (candidates for a gap, not a claim)
- Sections 3 to 7 that are empty and would help (certifications, third-party proof for cover letters)
