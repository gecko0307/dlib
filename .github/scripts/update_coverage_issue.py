#!/usr/bin/env python3
"""Rewrite the per-package coverage checklist of a GitHub issue using Coveralls data.

Usage: update_coverage_issue.py issue.md   (the file is edited in place)
"""
import json, re, sys, urllib.request

REPO = "gecko0307/dlib"
BRANCH = "master"
THRESHOLD = 65  # tick the box at or above this percentage
SITE = "https://coveralls.io"
LINE = re.compile(r"^- \[[ xX]\] \[dlib\.(\w+)\]\([^)]*\) - \d+%", re.M)

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "dlib-coverage-bot",
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)

def source_files(sha):
    page, pages = 1, 1
    while page <= pages:
        data = get_json(f"{SITE}/builds/{sha}/source_files.json?page={page}")
        files = data["source_files"]
        if isinstance(files, str):  # list may arrive as a JSON-encoded string
            files = json.loads(files)
        yield from files
        pages = int(data.get("total_pages", 1))
        page += 1

def package_totals(files):
    totals = {}
    for f in files:
        m = re.search(r"(?:^|/)dlib/(\w+)/", f["name"].replace("\\", "/"))
        if m:
            t = totals.setdefault(m.group(1), [0, 0])
            t[0] += int(f["covered_line_count"])
            t[1] += int(f["relevant_line_count"])
    return totals

def update(body, totals):
    def replace(m):
        pkg = m.group(1)
        covered, relevant = totals.get(pkg, (0, 0))
        if not relevant:
            print(f"warning: no data for dlib.{pkg}, line left as is", file=sys.stderr)
            return m.group(0)
        pct = round(100 * covered / relevant)
        box = "x" if pct >= THRESHOLD else " "
        return f"- [{box}] [dlib.{pkg}]({SITE}/github/{REPO}?branch={BRANCH}) - {pct}%"
    new, count = LINE.subn(replace, body)
    if not count:
        sys.exit("error: no checklist lines found in the issue body")
    for pkg in sorted(set(totals) - set(LINE.findall(body))):
        print(f"note: dlib.{pkg} has coverage data but is not in the checklist", file=sys.stderr)
    return new

def main():
    path = sys.argv[1]
    sha = get_json(f"{SITE}/github/{REPO}.json?branch={BRANCH}")["commit_sha"]
    totals = package_totals(source_files(sha))
    if not totals:
        sys.exit("error: Coveralls returned no dlib source files")
    with open(path, encoding="utf-8", newline="") as f:
        body = f.read()
    new = update(body, totals)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(new)

if __name__ == "__main__":
    main()
