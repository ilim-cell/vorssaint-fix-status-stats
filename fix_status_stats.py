#!/usr/bin/env python3
"""Writes fix-status.svg and days.json from live GitHub data. Needs `gh`, signed in.

usage: fix_status_stats.py [output folder]
"""
import datetime, itertools, json, pathlib, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

REPO = "vorssaint/vorssaint-utils"
# Where the graphic is published.
HOME = "ilim-cell/vorssaint-fix-status-stats"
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
               "--search", f"merged:>={SINCE}", "--json", "number,body")
    if len(found) == 1000:
        raise SystemExit("1000 merged pull requests reached, the count would be wrong")
    return found


def unlabelled_candidates():
    found = gh("issue", "list", "--repo", REPO, "--state", "open", "--limit", "10000", "--json", "number,labels")
    return {i["number"] for i in found if not STATUS & {l["name"] for l in i["labels"]}}


def blocked_on(day):
    start = max(f"{day}T00:00:00Z", SINCE)
    return gh("api", "--method", "GET", f"repos/{REPO}/actions/workflows/issue-fix-status.yml/runs",
              "-f", "event=pull_request_target", "-f", "status=startup_failure",
              "-f", f"created={start}..{day}T23:59:59Z", "-f", "per_page=1")["total_count"]


def blocked_by_day(days):
    """Counts per day. Days that are over never change, so they are read back
    from the last published copy instead of being asked for again."""
    try:
        known = gh("api", "-H", "Accept: application/vnd.github.raw+json",
                   f"repos/{HOME}/contents/days.json?ref=output")
    except (subprocess.CalledProcessError, ValueError):
        known = {}
    ask = [d for d in days if d not in known or d in days[-2:]]
    with ThreadPoolExecutor(8) as pool:
        known.update(zip(ask, pool.map(blocked_on, ask)))
    return {d: known[d] for d in days}


# The look follows the graphics on github.com/ilim-cell: the same colours and
# type, and a chart wiped in behind a cursor. The numbers tick up with it, and
# the headline always shows the total at the point the cursor has reached.
WIDTH, HEIGHT = 620, 190
BEGIN, REVEAL, FRAMES = 0.35, 2.2, 66
EASE = (0.3, 0.0, 0.2, 1.0)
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


def eased(t):
    """How far the cursor is at time t, both from 0 to 1, on the EASE curve."""
    def bezier(u, a, b):
        return 3 * a * u * (1 - u) ** 2 + 3 * b * u * u * (1 - u) + u ** 3
    low, high = 0.0, 1.0
    for _ in range(30):
        middle = (low + high) / 2
        low, high = (middle, high) if bezier(middle, EASE[0], EASE[2]) < t else (low, middle)
    return bezier(low, EASE[1], EASE[3])


def ticking(final, at, x, y, size, anchor, moving):
    """A number that counts up. An image cannot run a script, so every value it
    passes through is its own text, shown for its own moment."""
    if not moving:
        return label(x, y, f"{final:,}", size, "e-f", anchor, True)
    steps = []
    for n in range(FRAMES + 1):
        value = final if n == FRAMES else min(final, int(at(eased(n / FRAMES))))
        if not steps or steps[-1][1] != value:
            steps.append((BEGIN + REVEAL * n / FRAMES, value))
    texts = []
    for i, (start, value) in enumerate(steps):
        begin = 0 if i == 0 else start
        end = f'dur="{steps[i + 1][0] - begin:.3f}s"' if i + 1 < len(steps) else 'fill="freeze"'
        texts.append(f'<text x="{x}" y="{y}" visibility="hidden">{value:,}<set attributeName="visibility" '
                     f'to="visible" begin="{begin:.3f}s" {end}/></text>')
    return f'<g class="e-f" font-size="{size}" font-weight="600" text-anchor="{anchor}">{"".join(texts)}</g>'


def along(values, share):
    """The value a share of the way through the list, between its points."""
    place = share * (len(values) - 1)
    i = min(int(place), max(len(values) - 2, 0))
    return values[i] + (values[min(i + 1, len(values) - 1)] - values[i]) * (place - i)


def chart(values, top, base, moving):
    right = WIDTH - 5
    peak, step = max(values) or 1, right / max(len(values) - 1, 1)
    points = [(i * step, base - v / peak * (base - top)) for i, v in enumerate(values)]
    line = "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    body = (f'<path d="M0 {base}L{line}L{points[-1][0]:.1f} {base}Z" class="w"/>'
            f'<path d="M{line}" class="d-s" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
    x, y = points[-1]
    dot = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" class="e-f r" stroke-width="2"/>'
    if not moving:
        return body + dot
    box = f'y="{top - 6}" height="{base - top + 8}"'
    move = (f'from="0" to="{right}" begin="{BEGIN}s" dur="{REVEAL}s" fill="freeze" calcMode="spline" '
            f'keyTimes="0;1" keySplines="{" ".join(map(str, EASE))}"')
    return (f'<clipPath id="wipe"><rect x="0" {box} width="0"><animate attributeName="width" {move}/></rect></clipPath>'
            f'<g clip-path="url(#wipe)">{body}</g>'
            f'<rect {box} width="2" class="d-f" opacity="0"><animate attributeName="x" {move}/>'
            f'<set attributeName="opacity" to="0.55" begin="{BEGIN}s"/>'
            f'<set attributeName="opacity" to="0" begin="{BEGIN + REVEAL:.2f}s"/></rect>'
            + appear(dot, BEGIN + REVEAL - 0.15, moving, 0.35))


def drawing(blocked, missed, merged_count, totals, when, moving):
    parts = [appear(ticking(blocked, lambda p: along(totals, p), 0, 50, 52, "start", moving)
                    + label(0, 72, "blocked bot runs", 12, "m-f"), 0.10, moving)]
    for i, (value, text) in enumerate([(missed, "open issues not labelled"), (merged_count, "PRs merged")]):
        parts.append(appear(ticking(value, lambda p, v=value: v * p, WIDTH, 30 + i * 40, 19, "end", moving)
                            + label(WIDTH, 47 + i * 40, text, 11, "m-f", "end"), 0.20 + i * 0.12, moving))
    parts.append(chart(totals, 112, 160, moving))
    parts.append(appear(label(0, 182, "since 2 dec 2026", 11, "m-f")
                        + label(WIDTH, 182, f"updated {when.lower()}", 11, "m-f", "end"), 0.45, moving))
    return "".join(parts)


def svg(blocked, missed, merged_count, totals, when):
    said = f"{blocked:,} blocked bot runs, {missed:,} open issues not labelled, {merged_count:,} PRs merged"
    data = (blocked, missed, merged_count, totals, when)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" fill="none" '
            f'font-family="{MONO}" role="img" aria-labelledby="t d">'
            f'<title id="t">Issue fix-status bot since 2 December 2026</title>'
            f'<desc id="d">{said}. The chart adds up the blocked runs day by day. '
            f'Updated {when}.</desc>{style()}'
            f'<g class="moving">{drawing(*data, True)}</g><g class="still">{drawing(*data, False)}</g></svg>\n')


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    first = datetime.date.fromisoformat(SINCE[:10])
    days = [(first + datetime.timedelta(n)).isoformat() for n in range((now.date() - first).days + 1)]
    with ThreadPoolExecutor() as pool:
        m, c, b = pool.submit(merged), pool.submit(unlabelled_candidates), pool.submit(blocked_by_day, days)
        prs, open_unlabelled, per_day = m.result(), c.result(), b.result()
    named = {int(n) for pr in prs for n in REFERENCE.findall(pr["body"] or "")}
    totals = [0, *itertools.accumulate(per_day.values())]
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    (out / "fix-status.svg").write_text(svg(totals[-1], len(named & open_unlabelled), len(prs), totals,
                                            now.strftime("%-d %b, %H:%M UTC")))
    (out / "days.json").write_text(json.dumps(per_day, indent=1) + "\n")
    print(totals[-1], len(named & open_unlabelled), len(prs), list(per_day.values()))


main()
