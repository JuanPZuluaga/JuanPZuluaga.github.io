#!/usr/bin/env python3
"""Refresh data/citations.json from Google Scholar.

Scholar sometimes blocks automated requests (CAPTCHA), especially from CI runners.
When that happens the previous file is kept untouched, so numbers never regress.
Manual override: edit data/citations.json by hand; the next successful fetch overwrites it.
"""
import datetime, difflib, html, json, pathlib, re, sys, urllib.request

import yaml  # PyYAML

SCHOLAR_ID = "_9_Ja2MAAAAJ"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/citations.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

def norm(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())[:60]

def fetch():
    url = f"https://scholar.google.com/citations?user={SCHOLAR_ID}&hl=en&cstart=0&pagesize=100"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "ignore")

def parse(s):
    std = [int(x) for x in re.findall(r'class="gsc_rsb_std">(\d+)<', s)]
    if len(std) < 6:
        raise ValueError("stats table not found (blocked or layout changed)")
    years = [int(y) for y in re.findall(r'class="gsc_g_t"[^>]*>(\d{4})<', s)]
    counts = [int(c) for c in re.findall(r'class="gsc_g_al">(\d+)<', s)]
    rows = re.findall(r'class="gsc_a_at">(.*?)</a>.*?class="gsc_a_ac gs_ibl"[^>]*>(\d*)<', s, re.S)
    scholar = {norm(html.unescape(t)): int(c) for t, c in rows if c}
    # Key counts by the titles in data/publications.yaml (what the templates look up),
    # matching Scholar titles approximately since wording often differs slightly.
    pubs = yaml.safe_load(open(ROOT / "data/publications.yaml"))
    per_paper = {}
    for p in pubs:
        k = norm(p["title"])
        best = difflib.get_close_matches(k, list(scholar), n=1, cutoff=0.75)
        if best:
            per_paper[k] = scholar[best[0]]
    return {
        "source": "Google Scholar",
        "updated": datetime.date.today().isoformat(),
        "citations": std[0], "h_index": std[2], "i10_index": std[4],
        "citations_by_year": [{"year": y, "citations": c} for y, c in zip(years, counts)],
        "per_paper": per_paper,
    }

def main():
    try:
        data = parse(fetch())
    except Exception as e:
        print(f"Scholar fetch failed, keeping existing {OUT.name}: {e}", file=sys.stderr)
        return 0
    OUT.write_text(json.dumps(data, indent=2) + "\n")
    print(f"citations={data['citations']} h={data['h_index']} i10={data['i10_index']} matched={len(data['per_paper'])} papers")
    return 0

if __name__ == "__main__":
    sys.exit(main())
