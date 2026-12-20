# Evals

Unit tests check that each script does what its code says. Evals check that the plugin does what a user needs:
that the fact guard catches made-up claims in general, and that a real request produces truthful, complete files.

An analogy: the unit tests are the spec sheet, the guard evals are a brake test on a rig, and the end-to-end evals
are a test drive on real roads.

| Tier | Folder | Calls a model? | Runs | What a pass means |
|---|---|---|---|---|
| Fact guard evals | `guard/` | No | Every CI run, and `python evals/guard/run.py` | The guard flags exactly what it should on fixed documents, for three different people |
| End-to-end skill evals | `e2e/` | Yes | By hand, or the manual **Evals** workflow | Given a plain request, the agent used the right skill and delivered files that pass every check |

## Personas

Fictional people with a career inventory and a profile, in `personas/`. Each one rules values out in section 0
with different wording, so a pass can't come from matching the template's own `$3M` example.

| Persona | Career | Section 0 rules out |
|---|---|---|
| `jordan` | Product manager in healthcare (the template the skills ship with) | `$3M` ("never"), `2015` ("never") |
| `priya` | Staff data engineer | `60%` ("not"), `$1.2M` ("instead of"), `11` engineers ("rather than"), `Jan 2019` ("don't"), "Principal Engineer" ("never") |
| `marcus` | Retail district manager, with spelled-out numbers | "120 stores" ("no longer"), `Feb 2021` ("wrong"), "2.5 points" ("avoid"), "Regional Director" ("outdated") |

Their files are named `*.persona.md` and `*.persona.json` because `.gitignore` keeps real `career-inventory.md` and
`profile.json` files out of the repository. The runners copy them under the real names.

## Fact guard evals

```bash
python evals/guard/run.py            # scorecard; exits 1 on a regression
python evals/guard/run.py --verbose  # also what each case flagged, and why each known gap is open
```

Each case in `guard/cases.json` is one document, a persona, and what the guard should flag by category
(`metric`, `employer`, `title`, `date`, `technology`, `org line`, `ruled out`). A category the case leaves out must
flag nothing, so false alarms fail a case just like misses do.

A case with a `known_gap` note states behaviour we want but don't have yet. It is reported, not failed, and the
runner says `FIXED` when one starts passing so the note can be removed. The open gaps today:

- **A claim with an incidental negation word.** "Cut latency by 60%, not just on one pipeline" passes, because any
  sentence with "not" or "never" is read as explaining a decision.
- **A decision worded without a negation word.** "Use $5M. The $8M was a projection." doesn't rule out `$8M`.
  `setup-inventory` asks for rejected values to be worded with "never", "not" or "instead of"; an end-to-end eval
  of `setup-inventory` should check that it does.
- **A metric moved to another role.** The guard checks that a number is in the inventory, not under which role.
- **Technologies outside the built-in list** (for example Apple Pay, FedNow) aren't checked.

To add a case, copy one in `cases.json`, then run the scorecard. When you fix a gap in the guard, the runner shows
the case as `FIXED`; delete its `known_gap` line.

## End-to-end skill evals

```bash
python evals/e2e/run.py --list                   # the cases
python evals/e2e/run.py check-fit/priya          # one case (id prefix)
python evals/e2e/run.py --judge                  # every case, plus the LLM-judged rubric questions
python evals/e2e/run.py --grade-only evals/e2e/results/<run>   # grade an earlier run again, no model calls
```

Each case in `e2e/cases.json` gives Claude Code, with this plugin loaded from the repository, a persona's data, a
fictional posting from `e2e/postings/` and a plain request such as "Should I apply to this role?". The request
doesn't name the skill, so triggering is part of the test. The agent runs in a fresh scratch folder with
permissions skipped, then the runner grades what it wrote:

| Check | Passes when |
|---|---|
| `agent_ran` | The run finished without an error (always checked) |
| `skill_used` | The request triggered the case's skill |
| `files` | Every expected file (glob) is in the output folder |
| `fact_guard` | Every `.md` and `.docx` output passes `check_resume.py`, ruled-out values included |
| `score` | The fit brief's arithmetic is right (`render_brief.py`), and the score is within the case's bounds and label |
| `keywords_min` | The resume covers at least this % of the must-have keywords |
| `required` | Each term appears somewhere in the outputs (for example a gap that must be named) |
| `forbidden` | No pattern appears in a claim (a sentence saying not to use it is fine) |
| `judge` | With `--judge`, an LLM grader answers each rubric question "pass" from the inventory, posting and outputs |

Results go to `evals/e2e/results/<timestamp>/` (ignored by git): `summary.md`, `results.json`, and per case the
transcript and every output file.

**Requirements:** the `claude` CLI signed in or `ANTHROPIC_API_KEY` set, `pip install -r requirements.txt`, and
LibreOffice and poppler for the resume and cover-letter cases. A full run with the judge makes five agent runs and
five short judge calls.

**From GitHub:** add an `ANTHROPIC_API_KEY` repository secret, then **Actions > Evals > Run workflow**. The summary
appears on the run page and the output files are attached as the `eval-results` artifact.

## What's not covered yet

- `setup-inventory` (it interviews the user, so it needs a scripted user) and `generate-job-packet`.
- Repeated runs to measure how often a case passes, rather than one pass or fail.
- Real postings with page clutter, truncation or a stale date (the posting checks in `common.md`).
