#!/usr/bin/env python3
"""Render a Fit Brief (markdown) as one self-contained HTML page, and check its fit score.

The skill drafts `Fit Brief.md`, runs the fact guard on it, then runs this script to produce `Fit Brief.html`
(the default deliverable). The markdown is kept alongside only when the user asks for it (see --drop-md).
Standard library only; the page has no external fonts, scripts or images.

Usage:
    python render_brief.py "Fit Brief.md"                 # writes "Fit Brief.html" next to it, checks the score
    python render_brief.py "Fit Brief.md" --drop-md       # same, then deletes the .md (HTML only)
    python render_brief.py "Fit Brief.md" --check         # only check the score, write nothing
    python render_brief.py "Fit Brief.md" --out other.html

Score rules checked (see references/fit-brief.md):
    - the headline is  **Fit score: N/100 (Strong|Good|Stretch)**
    - the component table has Score and Max columns, and the Max column adds up to 100
    - N equals the sum of the component scores, or 59 when a blocker caps it (and the sum is above 59)
    - the label matches the band: 80+ Strong, 60-79 Good, below 60 Stretch
Exit code 1 if any check fails, so a wrong score never ships.
"""
import html
import re
import sys
from pathlib import Path

CAP = 59
HEADLINE = re.compile(r"\*\*\s*Fit score:?\s*(\d{1,3})\s*/\s*100\s*[\(—–:-]*\s*(Strong|Good|Stretch)\s*\)?\s*\.?\s*\*\*", re.I)


def band(n):
    return "Strong" if n >= 80 else "Good" if n >= 60 else "Stretch"


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_score(md):
    """Return (problems, info) where info has score, label, rows [(name, score, max, basis)], blockers."""
    problems, info = [], {}
    m = HEADLINE.search(md)
    if not m:
        return ["no headline like '**Fit score: 74/100 (Good)**' found"], info
    info["score"], info["label"] = int(m.group(1)), m.group(2).capitalize()
    rows, header = [], None
    for line in md.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            if header and rows:
                break
            continue
        cells = split_row(s)
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        low = [c.lower() for c in cells]
        if header is None:
            if "score" in low and "max" in low:
                header = low
            continue
        d = dict(zip(header, cells))
        try:
            rows.append((d.get(header[0], ""), int(d["score"]), int(d["max"]), d.get("basis", "")))
        except (KeyError, ValueError):
            problems.append(f"component row has a non-numeric Score or Max: {s}")
    info["rows"] = rows
    bm = re.search(r"\*\*\s*Blockers:?\s*\*\*\s*(.+)", md, re.I)
    info["blockers"] = bm.group(1).strip() if bm else ""
    if not rows:
        problems.append("no component table with Score and Max columns found")
        return problems, info
    total, maxsum = sum(r[1] for r in rows), sum(r[2] for r in rows)
    if maxsum != 100:
        problems.append(f"component Max values add up to {maxsum}, not 100")
    for name, sc, mx, _ in rows:
        if sc < 0 or sc > mx:
            problems.append(f"'{name}' scores {sc} out of {mx}")
    none = info["blockers"].lower().rstrip(".") in ("", "none", "no blockers", "n/a")
    expected = total if none else min(total, CAP)
    if info["score"] != expected:
        why = "components add up to %d" % total + ("" if none else f" and a blocker caps the score at {CAP}")
        problems.append(f"headline says {info['score']} but {why}, so it should be {expected}")
    if not none and not info["blockers"]:
        problems.append("missing '**Blockers:**' line (write 'none' if there are none)")
    if info["label"] != band(info["score"]):
        problems.append(f"label '{info['label']}' doesn't match score {info['score']} (should be {band(info['score'])})")
    return problems, info


# ---------------------------------------------------------------------------------------------------------------
# Small markdown -> HTML (only what the brief template uses)
# ---------------------------------------------------------------------------------------------------------------

def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    return s


def sev_class(cell):
    low = cell.strip().lower()
    return f' class="sev-{low}"' if low in ("blocker", "moderate", "minor") else ""


def table_html(rows):
    head, body = rows[0], rows[1:]
    out = ["<div class=\"tw\"><table>", "<thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"]
    for r in body:
        out.append("<tr>" + "".join(f"<td{sev_class(c)}>{inline(c)}</td>" for c in r) + "</tr>")
    out.append("</tbody></table></div>")
    return "\n".join(out)


def score_card(info):
    n, label = info["score"], info["label"]
    bars = []
    for name, sc, mx, basis in info["rows"]:
        pct = round(100 * sc / mx) if mx else 0
        bars.append(
            f'<div class="comp"><div class="cn">{inline(name)}</div>'
            f'<div class="bar" role="img" aria-label="{html.escape(name)}: {sc} of {mx}"><span style="width:{pct}%"></span></div>'
            f'<div class="cs">{sc}<small>/{mx}</small></div><div class="cb">{inline(basis)}</div></div>')
    blockers = info["blockers"]
    blk = ""
    if blockers and blockers.lower().rstrip(".") not in ("none", "no blockers", "n/a"):
        blk = f'<p class="blockers"><strong>Blockers:</strong> {inline(blockers)}</p>'
    else:
        blk = '<p class="blockers ok"><strong>Blockers:</strong> none</p>'
    return (f'<section class="score {label.lower()}"><div class="big"><span class="num">{n}</span><small>/100</small>'
            f'<span class="lab">{label}</span></div><div class="comps">{"".join(bars)}{blk}</div></section>')


CSS = """
:root{--bg:#fff;--fg:#1d2330;--mut:#5b6475;--line:#d9dde5;--card:#f5f7fa;--strong:#0f7b4a;--good:#1f5fbf;--stretch:#a35a00;--bar:#e3e7ee}
@media(prefers-color-scheme:dark){:root{--bg:#14171d;--fg:#e8ebf1;--mut:#a3abbb;--line:#2c3340;--card:#1c2028;--strong:#4cc38a;--good:#6ea2f0;--stretch:#e8a54b;--bar:#2c3340}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:860px;margin:0 auto;padding:32px 20px 64px}h1{font-size:1.6rem;line-height:1.25;margin:0 0 20px}
h2{font-size:1.15rem;margin:32px 0 8px;padding-bottom:6px;border-bottom:1px solid var(--line)}p{margin:8px 0}
ul,ol{padding-left:22px}code{background:var(--card);padding:1px 5px;border-radius:4px;font-size:.92em}
.score{display:grid;grid-template-columns:150px 1fr;gap:24px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin:0 0 20px}
.big{text-align:center}.num{font-size:3.4rem;font-weight:700;line-height:1}.big small{font-size:1rem;color:var(--mut)}
.lab{display:block;margin-top:6px;font-weight:700;letter-spacing:.04em;text-transform:uppercase}
.strong .num,.strong .lab{color:var(--strong)}.good .num,.good .lab{color:var(--good)}.stretch .num,.stretch .lab{color:var(--stretch)}
.comp{display:grid;grid-template-columns:minmax(120px,170px) 1fr 52px;gap:2px 10px;align-items:center;margin-bottom:10px}
.cn{font-weight:600;font-size:.92rem}.bar{height:9px;background:var(--bar);border-radius:5px;overflow:hidden}
.bar span{display:block;height:100%;background:var(--good)}.strong .bar span{background:var(--strong)}.stretch .bar span{background:var(--stretch)}
.cs{text-align:right;font-weight:600}.cs small{color:var(--mut);font-weight:400}.cb{grid-column:2/4;color:var(--mut);font-size:.85rem}
.blockers{margin:6px 0 0;font-size:.92rem}.blockers.ok{color:var(--mut)}
.tw{overflow-x:auto;margin:10px 0}table{border-collapse:collapse;width:100%;font-size:.93rem}
th,td{text-align:left;vertical-align:top;padding:8px 10px;border-bottom:1px solid var(--line)}th{background:var(--card);font-weight:600}
.sev-blocker{color:var(--stretch);font-weight:700}.sev-moderate{font-weight:600}.sev-minor{color:var(--mut)}
@media(max-width:620px){.score{grid-template-columns:1fr}}
@media print{.score,table{break-inside:avoid}body{font-size:12pt}main{padding:0}}
"""


def render(md):
    problems, info = parse_score(md)
    lines = md.splitlines()
    body, title, i = [], "Fit brief", 0
    para, items, ordered, tbl = [], [], False, []

    def flush():
        nonlocal para, items, tbl
        if para:
            joined = para[0]
            for ln in para[1:]:  # label lines ("**Why:** ...") each start on their own line
                joined += ("<br>" if ln.startswith("**") else " ") + ln
            body.append("<p>" + inline(joined).replace("&lt;br&gt;", "<br>") + "</p>")
        if items:
            tag = "ol" if ordered else "ul"
            body.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
        if tbl:
            body.append(table_html(tbl))
        para, items, tbl = [], [], []

    in_comment = False
    card_done = False
    skip_table = False  # the component table is drawn inside the score card instead
    for raw in lines:
        s = raw.strip()
        if "<!--" in s and "-->" not in s:
            in_comment = True
            continue
        if in_comment:
            in_comment = "-->" not in s
            continue
        if s.startswith("<!--") and s.endswith("-->"):
            continue
        if info.get("rows") and HEADLINE.search(s):
            flush()
            if not card_done:
                body.append(score_card(info))
                card_done = True
            continue
        if re.match(r"\*\*\s*Blockers:?\s*\*\*", s, re.I) and card_done:
            continue
        if s.startswith("|"):
            cells = split_row(s)
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            if not tbl and "score" in [c.lower() for c in cells] and "max" in [c.lower() for c in cells] and card_done:
                skip_table = True
            if skip_table:
                continue
            if para or items:
                flush()
            tbl.append(cells)
            continue
        skip_table = False
        if tbl:
            flush()
        h = re.match(r"^(#{1,6})\s+(.*)$", s)
        if h:
            flush()
            level, text = len(h.group(1)), h.group(2)
            if level == 1:
                title = text
                body.append(f"<h1>{inline(text)}</h1>")
            else:
                body.append(f"<h{level}>{inline(text)}</h{level}>")
            continue
        m = re.match(r"^(?:[-*]\s+|(\d+)[.)]\s+)(.*)$", s)
        if m:
            if para:
                flush()
            ordered = bool(m.group(1))
            items.append(m.group(2))
            continue
        if not s:
            flush()
            continue
        if items and raw.startswith((" ", "\t")):
            items[-1] += " " + s
            continue
        if items:
            flush()
        para.append(s)
    flush()
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>{"".join(body)}</main></body></html>')
    return page, problems


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        print(__doc__)
        return 1
    src = Path(args[0])
    md = src.read_text(encoding="utf-8")
    page, problems = render(md)
    if "--check" in args:
        out = None
    elif "--out" in args:
        out = Path(args[args.index("--out") + 1])
    else:
        out = src.with_suffix(".html")
    for p in problems:
        print(f"SCORE PROBLEM: {p}")
    if problems:
        print("fix the score section in the markdown, then run this again")
        return 1
    print("FIT SCORE: components add up and the label matches the score")
    if out:
        out.write_text(page, encoding="utf-8")
        print(f"wrote {out}")
        if "--drop-md" in args and src.resolve() != out.resolve():
            src.unlink()
            print(f"removed {src} (HTML only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
