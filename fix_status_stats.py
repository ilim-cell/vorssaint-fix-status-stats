#!/usr/bin/env python3
"""Writes fix-status.svg from live GitHub data. Needs `gh`, signed in.

usage: fix_status_stats.py [output.svg]
"""
import datetime, json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

REPO = "vorssaint/vorssaint-utils"
# The last pull_request_target run that was not blocked ended the minute before.
SINCE = "2026-12-02T21:12:00Z"
STATUS = {"fixed (pending release)", "please confirm close", "summary"}
# The pattern the bot itself uses for a reference.
REFERENCE = re.compile(r"(?:refs?|references?|related to|fixes|fixed|closes?|resolves?)\s*:?\s*#(\d+)", re.I)


def gh(*args):
    out = subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def merged():
    found = gh("pr", "list", "--repo", REPO, "--state", "merged", "--limit", "1000",
               "--search", f"merged:>={SINCE}", "--json", "number,mergedAt,body")
    if len(found) == 1000:
        raise SystemExit("1000 merged pull requests reached, the count would be wrong")
    return found


def unlabelled_candidates():
    found = gh("issue", "list", "--repo", REPO, "--state", "open", "--limit", "10000", "--json", "number,labels")
    return {i["number"] for i in found if not STATUS & {l["name"] for l in i["labels"]}}


def failures():
    return gh("api", "--method", "GET", f"repos/{REPO}/actions/workflows/issue-fix-status.yml/runs",
              "-f", "event=pull_request_target", "-f", "status=startup_failure",
              "-f", f"created=>={SINCE}", "-f", "per_page=1")["total_count"]


# The look follows the graphics on github.com/ilim-cell: the same colours and
# type, numbers that fade in one after another, and a chart wiped in behind a
# cursor.
WIDTH, HEIGHT = 620, 190
REVEAL = 1.30
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
LIGHT = dict(data="#6e7681", emph="#424a53", dim="#6e7781", surface="#ffffff")
DARK = dict(data="#c9d1d9", emph="#f0f6fc", dim="#8b949e", surface="#0d1117")


def style():
    def block(t):
        return (f".d-f{{fill:{t['data']}}}.d-s{{stroke:{t['data']}}}.e-f{{fill:{t['emph']}}}"
                f".m-f{{fill:{t['dim']}}}.r{{stroke:{t['surface']}}}.w{{fill:{t['data']};opacity:.15}}")
    # Two copies are drawn, and a reader who prefers less motion gets the still one.
    return (f"<style>{block(LIGHT)}.still{{display:none}}"
            f"@media(prefers-color-scheme:dark){{{block(DARK)}}}"
            "@media(prefers-reduced-motion:reduce){.still{display:inline}.moving{display:none}}</style>")


def label(x, y, text, size, cls, anchor="start", bold=False):
    weight = ' font-weight="600"' if bold else ""
    return f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" text-anchor="{anchor}"{weight}>{text}</text>'


def appear(body, delay, moving, dur=0.45):
    if not moving:
        return f"<g>{body}</g>"
    return (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{delay:.2f}s" '
            f'dur="{dur}s" fill="freeze"/>{body}</g>')


def chart(values, top, base, moving):
    peak, step = max(values) or 1, (WIDTH - 5) / max(len(values) - 1, 1)
    points = [(i * step, base - v / peak * (base - top)) for i, v in enumerate(values)]
    line = "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    body = (f'<path d="M0 {base}L{line}L{points[-1][0]:.1f} {base}Z" class="w"/>'
            f'<path d="M{line}" class="d-s" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
    x, y = points[-1]
    dot = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" class="e-f r" stroke-width="2"/>'
    if not moving:
        return body + dot
    begin, box = 0.50, f'y="{top - 6}" height="{base - top + 8}"'
    return (f'<clipPath id="wipe"><rect x="0" {box} width="0"><animate attributeName="width" from="0" '
            f'to="{WIDTH}" begin="{begin}s" dur="{REVEAL}s" fill="freeze"/></rect></clipPath>'
            f'<g clip-path="url(#wipe)">{body}</g>'
            f'<rect {box} width="2" class="d-f" opacity="0"><animate attributeName="x" from="0" to="{WIDTH}" '
            f'begin="{begin}s" dur="{REVEAL}s" fill="freeze"/><set attributeName="opacity" to="0.55" '
            f'begin="{begin}s"/><set attributeName="opacity" to="0" begin="{begin + REVEAL}s"/></rect>'
            + appear(dot, begin + REVEAL, moving, 0.35))


def drawing(missed, failed, merged_count, by_day, when, moving):
    parts = [appear(label(0, 50, f"{missed:,}", 52, "e-f", bold=True)
                    + label(0, 72, "open issues not labelled", 12, "m-f"), 0.10, moving)]
    for i, (value, text) in enumerate([(failed, "blocked bot runs"), (merged_count, "PRs merged")]):
        parts.append(appear(label(WIDTH, 30 + i * 40, f"{value:,}", 19, "e-f", "end", True)
                            + label(WIDTH, 47 + i * 40, text, 11, "m-f", "end"), 0.30 + i * 0.12, moving))
    parts.append(chart(by_day, 112, 160, moving))
    parts.append(appear(label(0, 182, "since 2 dec 2026", 11, "m-f")
                        + label(WIDTH, 182, f"updated {when.lower()}", 11, "m-f", "end"), 0.60, moving))
    return "".join(parts)


def svg(missed, failed, merged_count, by_day, when):
    said = f"{missed:,} open issues not labelled, {failed:,} blocked bot runs, {merged_count:,} PRs merged"
    data = (missed, failed, merged_count, by_day, when)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" fill="none" '
            f'font-family="{MONO}" role="img" aria-labelledby="t d">'
            f'<title id="t">Issue fix-status bot since 2 December 2026</title>'
            f'<desc id="d">{said}. The chart adds up the unlabelled issues by the day their fix was merged. '
            f'Updated {when}.</desc>{style()}'
            f'<g class="moving">{drawing(*data, True)}</g><g class="still">{drawing(*data, False)}</g></svg>\n')


def main():
    with ThreadPoolExecutor() as pool:
        m, c, f = pool.submit(merged), pool.submit(unlabelled_candidates), pool.submit(failures)
        prs, open_unlabelled, failed = m.result(), c.result(), f.result()
    # Each unlabelled issue counts from the day its newest pull request merged.
    day = {}
    for pr in prs:
        for number in {int(n) for n in REFERENCE.findall(pr["body"] or "")} & open_unlabelled:
            day[number] = max(day.get(number, ""), pr["mergedAt"][:10])
    now = datetime.datetime.now(datetime.timezone.utc)
    first = datetime.date.fromisoformat(SINCE[:10])
    days = [(first + datetime.timedelta(n)).isoformat() for n in range((now.date() - first).days + 1)]
    by_day = [sum(d <= today for d in day.values()) for today in days]
    out = sys.argv[1] if len(sys.argv) > 1 else "fix-status.svg"
    with open(out, "w") as file:
        file.write(svg(len(day), failed, len(prs), by_day, now.strftime("%-d %b, %H:%M UTC")))
    print(len(day), failed, len(prs), by_day)


main()
