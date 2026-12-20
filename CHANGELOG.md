# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- `evals/`: evals for the plugin, in two tiers (see `evals/README.md`).
  - **Fact guard evals** (`evals/guard/`, no model calls, run in CI): 36 cases over three fictional personas with
    different careers and different ruled-out values, so they check the guard's rules in general rather than the
    template's examples. 30 pass; 6 record known gaps (a claim with an incidental "not" or "never", a decision
    worded without a negation word, a metric moved to another role, technologies outside the built-in list).
  - **End-to-end skill evals** (`evals/e2e/`, run on demand or from the manual `Evals` workflow): run Claude Code
    with the plugin on a persona and a posting, then grade the outputs: right skill used, files present, fact guard
    clean, fit score arithmetic and bounds, keyword coverage, forbidden values, and optional LLM-judged rubric
    questions.

### Fixed
- The fact guard accepted a figure, title or date that a section 0 decision rules out ("The older $3M came from a
  forecast, never use it"), because the decision itself put that value in the inventory. Such values are now
  reported as `UNVERIFIED ... ruled out by D3`, except in a sentence that itself says not to use them (a fit
  brief's "Inventory decisions that mattered" section). `check_inventory.py` lists them on a new `RULED OUT` line,
  and `setup-inventory` asks for rejected values to be worded so the guard can see them.
- The fact guard skipped the whole "Gaps and how to handle them" section of the fit brief, so an invented claim in
  its "Honest framing or adjacent evidence" column went unchecked. That column is now checked; the Gap, Severity
  and Prep columns still aren't.

## [0.3.0] - 2026-12-18

Every skill is now named for its outcome, the fit brief gets a score and an HTML page, and two skills are new:
`setup-inventory` and `write-cover-letter`.

### Changed (breaking)
- Renamed four skills. Update any saved prompts or slash commands (skills can't be aliased, so the old names stop
  working):

  | Old (0.2.0) | New |
  |---|---|
  | `job-fit` | `check-fit` |
  | `generate-resume` | `write-resume` |
  | `outreach-blurbs` | `write-outreach` |
  | `job-tailored-resume` | `generate-job-packet` |

  The set is now `setup-inventory`, `check-fit`, `write-resume`, `write-cover-letter`, `write-outreach` and
  `generate-job-packet`. The descriptions are written so no two skills claim the same trigger: `generate-job-packet`
  is the full packet for the application and the interview, and `check-fit` is the "should I apply?" answer.
- `write-resume` now produces the resume only; its `cl` and `all` switches are gone. Ask `write-cover-letter` for
  the letter. `generate-job-packet` still produces both (it runs `write-cover-letter` as its third step), and its
  `cl` switch now runs `write-cover-letter` alone.
- The fit brief is now delivered as `Fit Brief.html`, a self-contained page, by default. `Fit Brief.md` is kept
  alongside only when asked ("also the markdown", or the `md` switch on `generate-job-packet`). The fact guard still
  runs on the markdown draft before it is rendered, and `write-resume`, `write-cover-letter` and `write-outreach`
  read either file.
- First-run setup in `shared/common.md` now points to `setup-inventory`, and keeps a short manual fallback for
  skill-only installs.

### Added
- `setup-inventory` skill: builds, updates or reviews the career inventory and `profile.json`. Create mode gathers
  every resume version, extracts a fact table, asks which side wins on each conflict (recorded as `D<n>`
  decisions), confirms every number, and drafts the files. Update mode adds a new achievement, role or decision and
  shows exactly what changed. Review mode reports what the checks can't see.
- `setup-inventory/scripts/check_inventory.py`: fails on a missing marker or decisions section, a role without an
  org line or title, a bad date range, undefined or duplicate decisions, leftover placeholders and the fictional
  example data, and warns about untagged bullets and roles with no numbers. It reuses the fact guard's own role
  parser, so a passing inventory is one the guard can fully read.
- `write-cover-letter` skill, split out of the resume skill. It writes a one-page letter (.docx + .pdf) that reuses
  the resume's lead proof point and title and the fit brief's gaps, takes the "why this team" reason only from the
  posting, the user or a matching fetched page (never invented), and runs the fact guard with the target company and
  role allowed. Ships a ~290-word example spec that its own tests hold to the 250-350 word rule.
- Fit score (0-100) at the top of the fit brief, with a label (Strong 80+, Good 60-79, Stretch below 60) and a
  five-part breakdown: top outcomes covered (40), must-have keywords (25), level and years (15), domain (10) and
  nice-to-have keywords (10). A mandatory requirement the inventory can't meet caps the score at 59.
- `check-fit/scripts/render_brief.py`: renders the brief as HTML, and refuses to write it when the components don't
  add up, the cap isn't applied or the label doesn't match the score.
- `generate-job-packet` pauses before building documents when the score is below 60.

## [0.2.0] - 2026-12-11

First stable release of the outcome-based skills introduced in 0.2.0-beta.1. Before release, all four skills were
run end to end on three sample postings (an AI PM, a technical PM for a developer platform, and a stale,
truncated Product Owner posting) using the fictional example inventory.

### Added
- Fact guard (`check_resume.py`) now also checks employers, job titles, dates and technologies against the career
  inventory, and requires each resume org line and the title above it to match the inventory's role entry.
- The fact guard runs on `Fit Brief.md` and `Outreach.md` (markdown) as well as `.docx`; `job-fit` and
  `outreach-blurbs` carry a copy of the script and run it before delivering. `--company` / `--role` let a cover
  letter name the target employer and role.
- `.claude-plugin/icon.png` listing icon for the Claude plugin directory.

### Fixed
- Fact guard now checks single-digit counts that make a claim, such as "a team of 9 engineers" or a
  "4-person team". Before, any lone digit was skipped, so an invented team size passed.
- Fact guard now checks spelled-out numbers ("twelve clinics", "a dozen partners"). The word or its digit form
  must appear in the inventory.
- Keyword coverage matches a plural keyword against singular wording in the document ("dashboards" now matches
  "dashboard", "user stories" matches "user story").
- A year followed by a comma ("Jun 2021, Portland") is no longer reported as an unverified metric.
- PDF conversion works on macOS and Windows: `build_docx.py` finds LibreOffice in its standard install folder when
  `soffice` isn't on PATH, says how to install it when it's missing, and converts with its own LibreOffice profile
  so an open LibreOffice window can't swallow the job. CI now also tests on macOS and Windows.

### Changed
- Plugin and marketplace version is now `0.2.0`.
- `.gitattributes` pins `eol=lf` on the catch-all `* text=auto` rule, as the Claude plugin directory requires.
- The README install demo is now an animated WebP (about 0.6 MB) instead of a 44 MB GIF, which was over the
  directory's 5 MiB per-file limit. The browser address bar, account name and everything behind the install
  dialogs are blurred in every frame.

## [0.2.0-beta.1] - 2026-11-03

### Changed
- Split `job-tailored-resume` into outcome-based skills: `job-fit`, `generate-resume` and `outreach-blurbs`.
  `job-tailored-resume` remains as a thin orchestrator that runs all three and accepts the same `r`, `cl`, `fit`
  and `out` switches.
- `tools/package.py` now builds one skill zip per skill (`<skill>-skill.zip`) next to the plugin zip.

### Added
- Expanded outreach templates: recruiter and hiring-manager variants, referral ask, follow-up and closed-posting wording.
- `shared/` source files and `tools/sync_shared.py` keep the common rules, posting analysis and example templates
  identical across skills.
- Layout tests: skill folder names match frontmatter, shared copies are in sync, referenced files exist.

## [0.1.0] - 2026-10-13

### Added
- `job-tailored-resume` skill: tailored resume (.docx + .pdf), cover letter, fit and gap brief, and outreach notes
  from a job posting.
- Fact guard (`check_resume.py`): every metric in a document must trace to the user's career inventory.
- Keyword coverage check against the posting's must-have and nice-to-have terms.
- First-run setup that builds a career inventory from the user's existing resumes.
- Annotated example inventory, profile and resume spec using fictional data.
- Setup guide for Claude Code, the Claude desktop app (Chat and Cowork) and claude.ai, including where the career
  inventory lives on each surface, a first-run check and troubleshooting.
- `tools/package.py`: builds `career-agency-plugin.zip` and `job-tailored-resume-skill.zip` for upload. Its
  exclusions mirror the personal-data patterns in `.gitignore`.
- Unit tests for the fact guard, keyword coverage and an end-to-end build (`python -m unittest discover -s tests`).
- Security tooling: Dependabot (pip, GitHub Actions), CI, CodeQL, `SECURITY.md`, `CODEOWNERS`, and a pinned
  `requirements.txt`. Workflow actions are pinned to commit SHAs.

### Changed
- Fact guard matches numbers as whole tokens, so "8%" is no longer accepted because the inventory says "18%".
  Emails, URLs and phone numbers in the contact line are no longer treated as metrics.
- `build_docx.py` parses its arguments with `argparse` and reports a missing LibreOffice or a malformed contact
  entry with a clear message.
- Skill script paths use `${CLAUDE_SKILL_DIR}` so they resolve in Claude Code and Cowork, and fall back to relative
  paths in claude.ai chat.
- Skill falls back to a .docx-only delivery when LibreOffice is unavailable in the sandbox.
