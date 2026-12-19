#!/usr/bin/env python3
"""Deterministic checks on a finished resume, cover letter, fit brief or outreach note.

1. Fact guard: every fact in the document must appear in the user's career inventory (career-inventory.md).
   - metrics: percentages, $ amounts, counts like 2,500+, 1.5M, <2 weeks, 12-member,
     "9 engineers", "twelve clinics"
   - employers: names after "at" / "joined" ("at Harbor Health")
   - titles: job titles such as "Senior Product Manager" or "Head of Platform"
   - dates: month-year ("Jun 2021") and years ("2010 – 2016"); dates with a day (letter dates) are skipped
   - technologies: a built-in list of languages, frameworks, clouds and tools (see TECHNOLOGIES)
   - org lines (resumes): each "Employer | ... | dates" line must match an inventory "Org line" exactly, and the
     title printed above it must be one the inventory allows for that role
   - ruled-out values: a figure, date or quoted title that a section 0 decision says never to use ("The older
     $3M came from a forecast, never use it") is flagged, even though the inventory mentions it
   Anything that doesn't trace back is printed as UNVERIFIED so it can be removed or traced to a source before
   the file goes out.
2. Keyword coverage (optional): given a JSON list of keywords/phrases pulled from the job posting, report which
   appear in the document (case-insensitive).

Usage:
    python check_resume.py out.docx        --inventory /path/to/career-inventory.md [--keywords keywords.json]
    python check_resume.py "Fit Brief.md"  --inventory ...
    python check_resume.py Outreach.md     --inventory ...
    python check_resume.py letter.docx     --inventory ... --company "Acme" --role "Group Product Manager"

The target company and role may be named without being in the inventory. Markdown files take them from their
"# <Company> — <Role>: ..." title; for a .docx pass --company / --role. In markdown, headings, the posting-status
note, the posting-describing sections of the fit brief ("What they're really hiring for", "Keyword coverage"), the
gaps table except its "Honest framing or adjacent evidence" column, and text between <!-- fact-guard: skip --> and
<!-- fact-guard: end --> are not checked.

If --inventory is omitted, the inventory is looked up in $CAREER_AGENCY_HOME, ./ and ~/.career-agency/.
If the file has <!-- INVENTORY START --> / <!-- INVENTORY END --> markers, only the text between
them counts as evidence; otherwise the whole file does.

keywords.json: ["assistant", "roadmap", "A/B testing", ...]  or
               {"must_have": [...], "nice_to_have": [...]}
"""
import json
import os
import re
import sys
from pathlib import Path

METRIC = re.compile(
    r"(?:[$<~]?\d[\d,]*(?:\.\d+)?\s?(?:%|\+|[KMB]\b|MM\b|x\b)?\+?)"
)


def find_inventory(explicit=None):
    """Resolve the career inventory file or exit with a clear message."""
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            sys.exit(f"inventory not found: {path}")
        return path
    candidates = []
    home = os.environ.get("CAREER_AGENCY_HOME")
    if home:
        candidates.append(Path(home).expanduser() / "career-inventory.md")
    candidates += [Path.cwd() / "career-inventory.md", Path.home() / ".career-agency" / "career-inventory.md"]
    for c in candidates:
        if c.is_file():
            return c
    sys.exit("career inventory not found: pass --inventory <path> or set CAREER_AGENCY_HOME")


# Contact details are not achievements: drop emails, URLs and phone numbers before looking for metrics.
NOT_METRICS = re.compile(
    r"\S+@\S+|https?://\S+|www\.\S+"
    r"|\(?\d{3}\)?[\s.-]\d{3,4}[\s.-]\d{4}|\d{3}-\d{4}"
)


# A word right after a lone digit makes it a count ("9 engineers", "4-person").
COUNT_FOLLOWS = re.compile(r"[\s-]+[A-Za-z]")

NUMBER_WORDS = {
    "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13", "fourteen": "14", "fifteen": "15",
    "sixteen": "16", "seventeen": "17", "eighteen": "18", "nineteen": "19", "twenty": "20",
    "thirty": "30", "forty": "40", "fifty": "50", "hundred": "100", "dozen": "12",
}
WORD_NUMBER = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", re.I)


def doc_text(path):
    from docx import Document  # imported here so the pure functions below can be used (and tested) without it
    d = Document(path)
    return "\n".join(p.text for p in d.paragraphs)


def norm(s):
    """Lower-case; drop thousands separators and the space in '20 %' / '1.5 M' so '2,500+' == '2500+'."""
    s = re.sub(r"(?<=\d),(?=\d)", "", s.lower())
    return re.sub(r"(?<=\d)\s+(?=[%+]|[kmb]|mm|x)", "", s)


def in_inventory(core, inv):
    """True if `core` appears in `inv` as a whole number: '8%' must not match inside '18%', or '12' inside '120000'."""
    pat = r"(?<![\d.])" + re.escape(core) + r"(?!\d|\.\d)"
    return re.search(pat, inv) is not None


def metric_tokens(text):
    toks = set()
    text = NOT_METRICS.sub(" ", text)
    for m in METRIC.finditer(text):
        tok = m.group(0).strip().rstrip(",")  # "2014," or "9," at the end of a clause
        digits = re.sub(r"\D", "", tok)
        if not digits:
            continue
        # ignore years, phone fragments and single small digits that are just list counts
        if re.fullmatch(r"(19|20)\d\d", tok):
            continue
        if len(digits) <= 1 and not re.search(r"[%$+KMB]", tok):
            # A lone digit is usually a list count or part of a name ("v2"), but "9 engineers" or a
            # "4-person team" is a claim: treat it as a metric when a word follows it.
            before = text[max(0, m.start() - 1):m.start()]
            if before.isalpha() or not COUNT_FOLLOWS.match(text, m.start() + len(m.group(0).rstrip().rstrip(","))):
                continue
        toks.add(tok)
    return toks


def word_numbers(text):
    """Spelled-out counts ("twelve clinics", "a dozen partners") that carry a claim like a digit would."""
    return {w.lower() for w in WORD_NUMBER.findall(text)}


def fact_guard(text, inventory):
    raw = Path(inventory).read_text(encoding="utf-8")
    m = re.search(r"<!-- INVENTORY START -->(.*)<!-- INVENTORY END -->", raw, re.S)
    inv = norm(m.group(1) if m else raw)  # the inventory (between markers, if present) is the only evidence
    unverified = []
    for tok in sorted(metric_tokens(text)):
        core = norm(tok).rstrip("+")
        if not in_inventory(core, inv):
            unverified.append(tok)
    for w in sorted(word_numbers(text)):
        # "twelve" passes if the inventory says "twelve" or "12"
        if not re.search(r"\b" + w + r"\b", inv) and not in_inventory(NUMBER_WORDS[w], inv):
            unverified.append(w)
    return unverified


# ---------------------------------------------------------------------------------------------------------------
# Beyond numbers: employers, titles, dates and technologies.
# The rule is the same as for metrics: a fact may appear in a document only if the inventory states it.
# ---------------------------------------------------------------------------------------------------------------

MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?"
         r"|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)")
MONTH_YEAR = re.compile(r"\b(" + MONTH + r")\.?\s+((?:19|20)\d\d)\b")
YEAR = re.compile(r"(?<![\d$.,/-])((?:19[5-9]|20\d)\d)(?![\d%])")
# A date with a day (a letter date, the date a posting went up) is never a career fact: careers are listed by month.
DAY_DATE = re.compile(r"\b" + MONTH + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+(?:19|20)\d\d\b"
                      r"|\b\d{1,2}\s+" + MONTH + r"\.?\s+(?:19|20)\d\d\b"
                      r"|\b(?:19|20)\d\d-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}/(?:19|20)?\d\d\b")
YEAR_RANGE = re.compile(r"(?:19|20)\d\d\s*[–—-]\s*(?:(?:19|20)\d\d|Present|Current|Now)\b", re.I)

TITLE_NOUN = (r"(?:Manager|Engineer|Developer|Owner|Designer|Analyst|Scientist|Architect|Consultant|Director"
              r"|Officer|Specialist|Strategist|Administrator|Researcher|Programmer|Founder|Co-[Ff]ounder|Intern"
              r"|President|VP|CTO|CPO|CEO|COO|CIO)")
TITLE = re.compile(r"\b(?:[A-Z][\w+&/-]*\.?[ \t]+){0,4}" + TITLE_NOUN + r"\b"
                   r"|\b(?:Head|Director|VP|Vice President)[ \t]+of[ \t]+[A-Z][\w+&/-]*(?:[ \t]+[A-Z][\w+&/-]*){0,2}")
# Capitalized words that can start a sentence before a title without being part of it ("As Senior PM ...").
LEADING_NOISE = {"a", "an", "the", "as", "our", "my", "your", "their", "his", "her", "former", "hi", "hello",
                 "dear", "and", "or", "with", "for", "to", "of", "at", "in", "on", "i", "i'm", "was", "is", "were",
                 "now", "then", "also", "became", "promoted", "served", "hired", "joined", "new", "current",
                 "previous", "previously", "while", "when", "after", "before", "currently"}
GENERIC_TITLES = {"hiring manager", "recruiter"}

# A name word may hold inner dots ("Node.js", "Co.Ltd") but never ends at one, so a name stops at a sentence end.
NAME_WORD = r"[A-Z][\w&'-]*(?:\.[\w&'-]+)*"
EMPLOYER_CUE = re.compile(r"\b(?:at|joined)[ \t]+((?:The[ \t]+)?" + NAME_WORD
                          + r"(?:[ \t]+(?:(?!I\b)" + NAME_WORD + r"|&|of))*)")

# Technologies the guard knows by name. Each tuple is one technology and its aliases; a document may name it only
# if the inventory names any alias. Aliases in CASE_SENSITIVE are also ordinary English words, so they only count
# when written with their usual capitals. Extend the list as needed: an unknown technology is simply not checked.
TECHNOLOGIES = [
    ("Python",), ("Java",), ("JavaScript", "JS"), ("TypeScript",), ("Kotlin",), ("Scala",), ("C#",), ("C++",),
    ("Golang",), ("Rust",), ("Swift",), ("SwiftUI",), ("Objective-C",), ("Ruby",), ("Ruby on Rails", "Rails"),
    ("PHP",), ("Perl",), ("Haskell",), ("Elixir",), ("Erlang",), ("Clojure",), ("MATLAB",), ("SAS",),
    ("Bash",), ("PowerShell",), ("SQL",), ("NoSQL",), ("GraphQL",), ("gRPC",), ("REST", "RESTful"),
    ("React",), ("React Native",), ("Angular", "AngularJS"), ("Vue", "Vue.js"), ("Svelte",), ("Next.js",),
    ("Node.js", "Node", "NodeJS"), ("Express.js",), (".NET", "ASP.NET"), ("Spring Boot",), ("Django",),
    ("Flask",), ("FastAPI",), ("Flutter",), ("iOS",), ("Android",), ("Redux",), ("Tailwind",), ("Webpack",),
    ("AWS", "Amazon Web Services"), ("Azure",), ("GCP", "Google Cloud"), ("Lambda", "AWS Lambda"), ("EC2",),
    ("S3",), ("DynamoDB",), ("SQS",), ("Kinesis",), ("CloudFormation",), ("Terraform",), ("Pulumi",),
    ("Ansible",), ("Docker",), ("Kubernetes", "K8s"), ("Helm",), ("OpenShift",), ("Istio",), ("Jenkins",),
    ("GitHub Actions",), ("GitLab",), ("CircleCI",), ("CI/CD",), ("Git",), ("GitHub",), ("Bitbucket",),
    ("Heroku",), ("Vercel",), ("Netlify",), ("Firebase",), ("Supabase",), ("Cloudflare",), ("Nginx",),
    ("Linux",), ("PostgreSQL", "Postgres"), ("MySQL",), ("SQL Server",), ("Oracle",), ("SQLite",),
    ("MongoDB",), ("Redis",), ("Elasticsearch",), ("Cassandra",), ("Snowflake",), ("BigQuery",),
    ("Redshift",), ("Databricks",), ("dbt",), ("Hadoop",), ("Hive",), ("Presto", "Trino"),
    ("Spark", "Apache Spark", "PySpark"), ("Kafka", "Apache Kafka"), ("RabbitMQ",), ("Airflow",),
    ("TensorFlow",), ("PyTorch",), ("Keras",), ("scikit-learn", "sklearn"), ("pandas",), ("NumPy",),
    ("MLflow",), ("Kubeflow",), ("SageMaker",), ("Vertex AI",), ("Bedrock", "Amazon Bedrock"),
    ("LangChain",), ("LlamaIndex",), ("Hugging Face",), ("OpenAI",), ("Copilot", "GitHub Copilot"),
    ("Tableau",), ("Power BI",), ("Looker",), ("Excel",), ("Mixpanel",), ("Amplitude",), ("Optimizely",),
    ("LaunchDarkly",), ("Datadog",), ("Splunk",), ("Grafana",), ("Prometheus",), ("New Relic",), ("Sentry",),
    ("PagerDuty",), ("Figma",), ("Jira",), ("Confluence",), ("Asana",), ("Salesforce",), ("HubSpot",),
    ("Zendesk",), ("ServiceNow",), ("SAP",), ("Workday",), ("Cerner",), ("FHIR",), ("HL7",), ("Okta",),
    ("Auth0",), ("Twilio",), ("Selenium",), ("Cypress",), ("Playwright",), ("Jest",),
    ("pytest",), ("JUnit",), ("Postman",), ("OpenAPI", "Swagger"), ("Unity",), ("Unreal", "Unreal Engine"),
]
CASE_SENSITIVE = {"JS", "Rust", "Swift", "Ruby", "Rails", "SAS", "Bash", "REST", "Node", "Lambda", "Helm",
                  "Git", "Oracle", "Snowflake", "Hive", "Presto", "Spark", "Airflow", "Copilot", "Looker",
                  "Excel", "Amplitude", "Sentry", "Prometheus", "Asana", "Workday", "Cypress", "Jest",
                  "Unity", "Unreal", "Bedrock", "dbt", "pandas", "Flask", "Redshift", "Kafka", "SQL", "Java",
                  "Swagger", "Postman"}


def term_regex(term, case_sensitive):
    return re.compile(r"(?<![A-Za-z0-9_+#.])" + re.escape(term) + r"(?![A-Za-z0-9_+#])",
                      0 if case_sensitive else re.I)


TECH_PATTERNS = [(group, [term_regex(a, a in CASE_SENSITIVE) for a in group],
                  [term_regex(a, False) for a in group]) for group in TECHNOLOGIES]


def inventory_text(inventory):
    """The evidence: the text between the INVENTORY markers, or the whole file."""
    raw = Path(inventory).read_text(encoding="utf-8")
    m = re.search(r"<!-- INVENTORY START -->(.*)<!-- INVENTORY END -->", raw, re.S)
    return m.group(1) if m else raw


def squash(s):
    """Compare loosely: lower case, one kind of dash, single spaces, no markdown emphasis or code ticks."""
    s = re.sub(r"[*_`]", "", s.lower())
    s = re.sub(r"\s*[–—-]\s*", " - ", s)
    return re.sub(r"\s+", " ", s).strip()


def mentions(phrase, text):
    """True if `phrase` appears in `text` as whole words, ignoring case, dashes and spacing."""
    p, t = squash(phrase), squash(text)
    return bool(p) and re.search(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", t) is not None


def month_key(month, year):
    return f"{month[:3].lower()} {year}"


def inventory_roles(inv):
    """Roles from the inventory template: each '#### ...' block with its 'Org line' and allowed titles.

    Returns a list of {"org_line": str, "titles": [str]}. Inventories written in another shape return [] and the
    resume-specific role checks are skipped (the generic checks still run)."""
    roles = []
    for block in re.split(r"^####\s+", inv, flags=re.M)[1:]:
        org = re.search(r"Org line:\s*`([^`]+)`", block)
        if not org:
            continue
        head = block.splitlines()[0]
        titles = []
        if re.search(r"\s[—–]\s", head):
            titles.append(re.sub(r"^[\d.]+\s*", "", re.split(r"\s[—–]\s", head)[0]).strip())
        for line in block.splitlines():
            if re.match(r"\s*-\s*(?:Title|Approved titles?)\s*:", line):
                titles += re.findall(r"[\"“]([^\"”]+)[\"”]", line)
        roles.append({"org_line": org.group(1).strip(), "titles": list(dict.fromkeys(t for t in titles if t))})
    return roles


def is_org_line(line):
    return " | " in line and (MONTH_YEAR.search(line) or YEAR_RANGE.search(line))


def date_problems(text, inv):
    inv_months = {month_key(m, y) for m, y in MONTH_YEAR.findall(inv)}
    inv_years = set(YEAR.findall(NOT_METRICS.sub(" ", inv)))
    text = DAY_DATE.sub(" ", NOT_METRICS.sub(" ", text))
    bad = []
    for m in MONTH_YEAR.finditer(text):
        if month_key(m.group(1), m.group(2)) not in inv_months:
            bad.append(m.group(0))
    for y in YEAR.findall(MONTH_YEAR.sub(" ", text)):
        if y not in inv_years:
            bad.append(y)
    return bad


def title_phrases(text):
    for m in TITLE.finditer(text):
        words = m.group(0).split()
        while len(words) > 1 and words[0].lower() in LEADING_NOISE:
            words = words[1:]
        phrase = " ".join(words).strip()
        if phrase.lower() not in GENERIC_TITLES and len(words) >= 1:
            yield phrase


def title_problems(text, inv, allow):
    bad = []
    for phrase in title_phrases(text):
        if not mentions(phrase, inv) and not any(mentions(phrase, a) for a in allow):
            bad.append(phrase)
    return bad


def employer_problems(text, inv, allow):
    bad = []
    for m in EMPLOYER_CUE.finditer(text):
        name = re.sub(r"^The\s+", "", m.group(1)).rstrip(".'")
        if re.fullmatch(MONTH, name) or re.fullmatch(r"(?:19|20)\d\d", name):
            continue
        if not mentions(name, inv) and not any(mentions(name, a) or mentions(a, name) for a in allow):
            bad.append(name)
    return bad


# A sentence that names a technology as something the candidate lacks ("no Kubernetes yet") isn't a claim.
GAP_WORDS = re.compile(r"\b(?:no|not|never|without|lacks?|lacking|missing|gaps?|learn|learning|isn't|doesn't|hasn't"
                       r"|haven't|hadn't|don't|didn't|new to|unfamiliar)\b", re.I)
SENTENCE = re.compile(r"[^.!?\n]+")


def technology_problems(text, inv):
    claims = " . ".join(s for s in SENTENCE.findall(text) if not GAP_WORDS.search(s))
    bad = []
    for group, doc_pats, inv_pats in TECH_PATTERNS:
        hit = next((m.group(0) for p in doc_pats for m in [p.search(claims)] if m), None)
        if hit and not any(p.search(inv) for p in inv_pats):
            bad.append(hit)
    return bad


def org_line_problems(lines, roles, inv):
    """Resume role headers: each org line must match an inventory org line, and the title above it must be one
    the inventory allows for that role. (A title the inventory never mentions is already reported by
    title_problems, so it isn't repeated here.)"""
    if not roles:
        return [], []
    by_org = {squash(r["org_line"]): r for r in roles}
    bad_org, bad_title = [], []
    prev = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if is_org_line(line):
            role = by_org.get(squash(line))
            if role is None:
                bad_org.append(line)
            elif (prev and role["titles"] and mentions(prev, inv)
                  and squash(prev) not in {squash(t) for t in role["titles"]}):
                bad_title.append(f"{prev}  (allowed for this role: {'; '.join(role['titles'])})")
        prev = line
    return bad_org, bad_title


ASK_SENTENCE = re.compile(r"\b(?:call|chat|talk|conversation|meeting|connect|spare|grab|of your time)\b", re.I)
ASK_DURATION = re.compile(r"\b\d{1,2}(?:-|\s+)?(?:minutes?|mins?)\b", re.I)


# A section 0 decision may name a value only to rule it out ("The older $3M came from a forecast, never use it").
# The inventory then contains that value, so without this check the guard would accept it.
NEGATION = re.compile(r"\b(?:never|not|no longer|avoid|wrong|incorrect|instead of|rather than|outdated|retired)\b"
                      r"|n't\b", re.I)
QUOTED = re.compile(r"[\"“]([^\"”\n]{2,60})[\"”]")
SENTENCE_END = re.compile(r"(?<=[.!?])[\"”)*]*\s+|\n")


def sentences(text):
    return [s for s in SENTENCE_END.split(text) if s and s.strip()]


def decisions_section(inv):
    """(section 0 text, the rest of the inventory). Section 0 runs from '### 0.' to the next '### ' heading."""
    m = re.search(r"^###\s+0\.?\s.*?(?=^###\s)", inv, re.M | re.S)
    if not m:
        m = re.search(r"^###\s+0\.?\s.*", inv, re.M | re.S)
    return (m.group(0), inv[:m.start()] + inv[m.end():]) if m else ("", inv)


def sentence_values(s):
    """The checkable values in one sentence as {(kind, key): text as written}: metrics, month-years, years and
    quoted phrases (a quoted number counts as a metric, not a phrase)."""
    vals = {("metric", norm(t).rstrip("+").lstrip("$~<")): t for t in metric_tokens(s)}
    vals.update({("month", month_key(mo, y)): f"{mo} {y}" for mo, y in MONTH_YEAR.findall(s)})
    vals.update({("year", y): y for y in YEAR.findall(MONTH_YEAR.sub(" ", NOT_METRICS.sub(" ", s)))})
    vals.update({("phrase", q.strip()): q.strip() for q in QUOTED.findall(s)
                 if not re.fullmatch(METRIC.pattern + r"|(?:19|20)\d\d", q.strip())})
    return vals


def ruled_out(inv):
    """Values that a section 0 decision rules out: {(kind, key): ("D3", "$3M")}.

    A value counts when a decision mentions it in a sentence that says not to use it ("never", "not", "don't",
    "instead of", ...), and neither another sentence of section 0 nor the rest of the inventory uses it as fact."""
    sec, rest = decisions_section(inv)
    rest_norm = norm(rest)
    rest_months = {month_key(mo, y) for mo, y in MONTH_YEAR.findall(rest)}
    rest_years = set(YEAR.findall(NOT_METRICS.sub(" ", rest)))
    banned, affirmed = {}, set()
    for row in re.findall(r"^\|\s*(D\d+)\s*\|(.*)$", sec, re.M):
        did, cells = row[0], [c.strip() for c in row[1].split("|")]
        decision = " ".join(cells[1:]) if len(cells) > 1 else cells[0]
        for s in sentences(re.sub(r"\*\*|__|`", "", decision)):
            for v, shown in sentence_values(s).items():
                if NEGATION.search(s):
                    banned.setdefault(v, (did, shown))
                else:
                    affirmed.add(v)

    def used_elsewhere(kind, value):
        if kind == "metric":
            return in_inventory(value, rest_norm)
        if kind == "month":
            return value in rest_months
        if kind == "year":
            return value in rest_years
        return mentions(value, rest)

    return {v: d for v, d in banned.items() if v not in affirmed and not used_elsewhere(*v)}


def ruled_out_problems(text, inv):
    """Values a decision rules out, used as fact in the document. A sentence that itself says not to use the value
    ("never the older $3M forecast", in a fit brief's decisions section) is not a claim."""
    banned = ruled_out(inv)
    if not banned:
        return []
    bad = []
    for s in sentences(DAY_DATE.sub(" ", text)):
        if NEGATION.search(s):
            continue
        found = sentence_values(s)
        for (kind, value), (did, shown) in banned.items():
            if (kind, value) in found or (kind == "phrase" and mentions(value, s)):
                bad.append(f"{found.get((kind, value), shown)}  (ruled out by {did})")
    return bad


def drop_ask_durations(text):
    """'15 minutes' in 'Could we find 15 minutes for a call?' is the ask, not a career metric.
    A sentence is an ask if it is a question or mentions a call, chat, meeting and the like."""
    def strip(s):
        t = s.group(0)
        return ASK_DURATION.sub(" ", t) if t.endswith("?") or ASK_SENTENCE.search(t) else t
    return re.sub(r"[^.!?]+[.!?]?", strip, text)


def check_facts(text, inventory, allow=()):
    """Run every fact check. Returns {category: [unverified items]} with empty lists when all is well.

    `allow` lists names that may appear without being in the inventory: the target company and role."""
    inv = inventory_text(inventory)
    allow = [a for a in allow if a]
    text = drop_ask_durations(text)
    lines = text.splitlines()
    prose = NOT_METRICS.sub(" ", text)
    org_bad, role_title_bad = org_line_problems(lines, inventory_roles(inv), inv)
    found = {
        "metric": fact_guard(DAY_DATE.sub(" ", text), inventory),  # "December 11, 2026" holds no metric
        "employer": employer_problems(prose, inv, allow),
        "title": title_problems(prose, inv, allow) + role_title_bad,
        "date": date_problems(text, inv),
        "technology": technology_problems(prose, inv),
        "org line": org_bad,
        "ruled out": ruled_out_problems(text, inv),
    }
    return {k: list(dict.fromkeys(v)) for k, v in found.items()}


# ---------------------------------------------------------------------------------------------------------------
# Markdown outputs (Fit Brief.md, Outreach.md)
# ---------------------------------------------------------------------------------------------------------------

# Sections that describe the posting, so they name skills and terms the candidate lacks.
POSTING_SECTIONS = ("what they're really hiring for", "what they’re really hiring for", "keyword coverage")
# In the gaps section only the table's "Honest framing or adjacent evidence" column is checked: it is where a brief
# could claim adjacent experience. The Gap, Severity and Prep columns describe what the candidate lacks.
GAPS_SECTION = "gaps"
GAP_EVIDENCE_COLUMN = re.compile(r"framing|evidence", re.I)
H1 = re.compile(r"^#\s+(.+?)\s+[—–-]\s+(.+?)(?::\s*(?:outreach|fit brief)\s*)?$", re.I)


def md_text(raw):
    """Turn a Fit Brief / Outreach markdown file into the text the guard should check.

    Returns (text, allow): `allow` holds the company and role from the '# <Company> — <Role>: ...' title.
    Left out: headings (template labels like '(287/300 characters)'), the posting-status note, the sections in
    POSTING_SECTIONS, the first column of 'Requirement' tables (those cells quote the posting), everything in the
    gaps section except the framing / adjacent-evidence column of its table, and anything between
    <!-- fact-guard: skip --> and <!-- fact-guard: end -->."""
    allow, out = [], []
    skip_section = skip_block = in_gaps = False
    keep_cols = None  # column indexes of the current table to check; None keeps them all
    for line in raw.splitlines():
        s = line.strip()
        if "<!-- fact-guard: skip -->" in s:
            skip_block = True
            continue
        if "<!-- fact-guard: end -->" in s:
            skip_block = False
            continue
        h = re.match(r"^(#{1,6})\s+(.*)$", s)
        if h:
            level, title = len(h.group(1)), h.group(2).strip()
            if level == 1:
                m = H1.match(s)
                if m:
                    allow += [m.group(1).strip(), m.group(2).strip()]
            if level <= 2:
                skip_section = title.lower().startswith(POSTING_SECTIONS)
                in_gaps = title.lower().startswith(GAPS_SECTION)
            continue
        if skip_block or skip_section:
            continue
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue  # separator row
            if not out or not out[-1].startswith("|"):  # header row
                first = cells[0].lower()
                if in_gaps or first.startswith("gap"):
                    keep_cols = [i for i, c in enumerate(cells) if GAP_EVIDENCE_COLUMN.search(c)]
                elif first.startswith("requirement"):
                    keep_cols = list(range(1, len(cells)))
                else:
                    keep_cols = None
                out.append("|")  # the header row holds column labels, not claims
                continue
            if keep_cols is not None:
                cells = [cells[i] for i in keep_cols if i < len(cells)]
            out.append("| " + " ; ".join(cells))  # not " | ", which would read as a resume org line
            continue
        if in_gaps:
            continue  # prose under the gaps heading describes what the candidate lacks
        s = re.sub(r"\*\*Posting status:\*\*.*?(?=\*\*|$)", " ", s)
        out.append(s)
    text = "\n".join(out)
    text = re.sub(r"\*\*|__|`", "", text)
    return text, allow


def read_document(path):
    """(text, allow) for a .docx, or a .md / .txt file such as Fit Brief.md or Outreach.md."""
    p = Path(path)
    if p.suffix.lower() == ".docx":
        return doc_text(p), []
    raw = p.read_text(encoding="utf-8")
    if p.suffix.lower() in (".md", ".markdown"):
        return md_text(raw)
    return raw, []


def coverage(text, kw):
    groups = kw if isinstance(kw, dict) else {"keywords": kw}
    report = {}

    def found(w):
        # whole-word / whole-phrase match, case-insensitive ("AI" won't match "said"),
        # tolerant of simple endings and hyphen/space variants ("stakeholders", "instrumented",
        # "consumer facing" for "consumer-facing")
        # A plural keyword also matches its singular ("REST APIs" / "REST API", "user stories" / "user story").
        forms = {w}
        if re.search(r"[^aeiou]ies$", w, re.I):
            forms.add(w[:-3] + "y")
        elif re.search(r"[^s]s$", w) and len(w) > 3:
            forms.add(w[:-1])
        for f in forms:
            pat = re.escape(f).replace(r"\-", r"[-\s]?").replace(r"\ ", r"[-\s]")
            if re.search(r"(?<![A-Za-z0-9])" + pat + r"(?:s|es|ed|d|ing)?(?![A-Za-z0-9])", text, re.I):
                return True
        return False

    for g, words in groups.items():
        hit = [w for w in words if found(w)]
        miss = [w for w in words if not found(w)]
        report[g] = {"covered": hit, "missing": miss,
                     "pct": round(100 * len(hit) / max(1, len(words)))}
    return report


def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


LABELS = {
    "metric": "metric not found in the career inventory",
    "employer": "employer not found in the career inventory",
    "title": "title not found in the career inventory",
    "date": "date not found in the career inventory",
    "technology": "technology not found in the career inventory",
    "org line": "org line doesn't match an inventory 'Org line'",
    "ruled out": "value a section 0 decision says never to use",
}


def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    path = sys.argv[1]
    inventory = find_inventory(arg("--inventory"))
    text, allow = read_document(path)
    allow += [a for a in (arg("--company"), arg("--role")) if a]
    found = check_facts(text, inventory, allow)
    clean = not any(found.values())
    print("FACT GUARD:", "all facts trace to the career inventory" if clean else "")
    for kind, items in found.items():
        for item in items:
            print(f"  UNVERIFIED {LABELS[kind]}: {item}")
    if "--keywords" in sys.argv:
        kw = json.loads(Path(arg("--keywords")).read_text(encoding="utf-8"))
        rep = coverage(text, kw)
        for g, r in rep.items():
            print(f"KEYWORDS [{g}] {r['pct']}% covered")
            if r["missing"]:
                print("  missing:", ", ".join(r["missing"]))
    words = len(text.split())
    print(f"WORD COUNT: {words}")

if __name__ == "__main__":
    main()
