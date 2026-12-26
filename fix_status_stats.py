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
               "--search", f"merged:>={SINCE}", "--json", "number,body")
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


def svg(columns, when):
    cells = []
    for i, (value, first, second) in enumerate(columns):
        x = 150 + i * 300
        cells.append(f'<text class="n" x="{x}" y="112">{value:,}</text>'
                     f'<text class="l" x="{x}" y="156">{first}</text><text class="l" x="{x}" y="184">{second}</text>')
    said = ", ".join(f"{v:,} {a} {b}" for v, a, b in columns)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 250" role="img" aria-labelledby="t d">
<title id="t">Issue fix-status bot since 2 December 2026</title>
<desc id="d">{said}. Updated {when}.</desc>
<style>
.b{{fill:#f6f8fa}}.n,.l{{fill:#1f2328}}.u{{fill:#59636e}}
text{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;text-anchor:middle}}
.n{{font-size:72px;font-weight:700}}.l{{font-size:20px;font-weight:600}}.u{{font-size:14px}}
@media (prefers-color-scheme:dark){{.b{{fill:#212025}}.n,.l{{fill:#fff}}.u{{fill:#b1b8c0}}}}
</style>
<rect class="b" width="900" height="250" rx="12"/>
{"".join(cells)}
<text class="u" x="450" y="226">Since 2 December 2026. Updated {when}</text>
</svg>
'''


def main():
    with ThreadPoolExecutor() as pool:
        m, c, f = pool.submit(merged), pool.submit(unlabelled_candidates), pool.submit(failures)
        prs, open_unlabelled, failed = m.result(), c.result(), f.result()
    named = {int(n) for p in prs for n in REFERENCE.findall(p["body"] or "")}
    when = datetime.datetime.now(datetime.timezone.utc).strftime("%-d %B %Y, %H:%M UTC")
    columns = [(len(named & open_unlabelled), "open issues", "not labelled"),
               (failed, "blocked", "bot runs"), (len(prs), "PRs merged", "since the block")]
    out = sys.argv[1] if len(sys.argv) > 1 else "fix-status.svg"
    with open(out, "w") as file:
        file.write(svg(columns, when))
    print(columns)


main()
