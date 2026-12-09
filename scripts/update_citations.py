#!/usr/bin/env python3
"""Fetch citation stats from Semantic Scholar (+ OpenAlex per-year trend) into data/citations.json."""
import json, re, sys, urllib.request, datetime, pathlib

S2_AUTHOR = "1390094355"          # Semantic Scholar: Juan Pablo Zuluaga
OPENALEX_AUTHOR = "A5078502662"   # OpenAlex main profile (ORCID 0000-0002-6947-2706)
ROOT = pathlib.Path(__file__).resolve().parent.parent

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "personal-site-citations/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def norm(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())[:60]

def main():
    a = get(f"https://api.semanticscholar.org/graph/v1/author/{S2_AUTHOR}?fields=paperCount,citationCount,hIndex")
    papers = get(f"https://api.semanticscholar.org/graph/v1/author/{S2_AUTHOR}/papers?fields=title,citationCount,externalIds&limit=500")["data"]
    by_title = {norm(p["title"]): p["citationCount"] for p in papers}
    by_arxiv = {p["externalIds"].get("ArXiv"): p["citationCount"] for p in papers if p.get("externalIds", {}).get("ArXiv")}
    counts = sorted((p["citationCount"] for p in papers), reverse=True)
    i10 = sum(c >= 10 for c in counts)
    per_year = []
    try:
        oa = get(f"https://api.openalex.org/authors/{OPENALEX_AUTHOR}")
        per_year = sorted(({"year": y["year"], "citations": y["cited_by_count"]} for y in oa["counts_by_year"]), key=lambda x: x["year"])
    except Exception as e:
        print("OpenAlex failed:", e, file=sys.stderr)
    # per-paper counts keyed by normalized title of publications.yaml entries
    import yaml  # PyYAML
    pubs = yaml.safe_load(open(ROOT / "data/publications.yaml"))
    per_paper = {}
    for p in pubs:
        c = None
        m = re.search(r"(\d{4}\.\d{4,5})", p.get("arxiv", "") or "")
        if m and m.group(1) in by_arxiv: c = by_arxiv[m.group(1)]
        if c is None: c = by_title.get(norm(p["title"]))
        if c is not None: per_paper[norm(p["title"])] = c
    out = {
        "source": "Semantic Scholar",
        "updated": datetime.date.today().isoformat(),
        "citations": a["citationCount"], "h_index": a["hIndex"], "i10_index": i10,
        "papers": a["paperCount"], "citations_by_year": per_year, "per_paper": per_paper,
    }
    (ROOT / "data/citations.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"citations={out['citations']} h={out['h_index']} matched {len(per_paper)}/{len(pubs)} papers")

if __name__ == "__main__":
    main()
