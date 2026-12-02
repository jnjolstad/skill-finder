#!/usr/bin/env python3
"""skill-finder: find candidate agent skills for a task. Search only, never installs.

Sources:
  local   a SQLite index built from a folder of cloned skill repos (see --index)
  github  GitHub code search for SKILL.md files (needs GITHUB_TOKEN, optional)

Usage:
  skill_finder.py "terraform azure" [--index PATH] [--github] [--limit 5] [--json]

Output is a ranked shortlist. Nothing is copied, cloned, or executed.
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import urllib.parse
import urllib.request

STOPWORDS = {"a", "an", "the", "for", "to", "of", "and", "or", "in", "on", "with", "my", "me", "i"}


def tokens(query):
    return [t for t in re.split(r"[^a-z0-9+#.-]+", query.lower()) if t and t not in STOPWORDS]


def score_text(terms, name, description):
    """Count term hits; name hits weigh more than description hits."""
    name, description = (name or "").lower(), (description or "").lower()
    score = 0
    for t in terms:
        if t in name:
            score += 3
        if t in description:
            score += 1
    return score


def local_candidates(index_path, terms):
    if not index_path or not os.path.exists(index_path):
        return []
    con = sqlite3.connect(f"file:{index_path}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select name, kind, description, source, path, license from items where kind='skill'"
        ).fetchall()
    finally:
        con.close()
    out = []
    for name, kind, desc, source, path, lic in rows:
        s = score_text(terms, name, desc)
        if s:
            out.append({
                "name": name, "source": f"local:{source}", "path": path,
                "license": lic, "description": (desc or "")[:200], "score": s,
                "stars": None, "pushed": None,
            })
    return out


def github_candidates(terms, token, limit=15):
    if not token:
        return [], "no GITHUB_TOKEN set; GitHub source skipped"
    q = " ".join(terms) + " filename:SKILL.md"
    url = "https://api.github.com/search/code?" + urllib.parse.urlencode({"q": q, "per_page": limit})
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "User-Agent": "skill-finder",
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
    except Exception as e:  # network or rate-limit: report, don't crash
        return [], f"GitHub search failed: {e}"
    out = []
    for item in data.get("items", []):
        repo = item["repository"]
        out.append({
            "name": os.path.basename(os.path.dirname(item["path"])) or item["path"],
            "source": f"github:{repo['full_name']}", "path": item["path"],
            "license": (repo.get("license") or {}).get("spdx_id") if repo.get("license") else None,
            "description": (repo.get("description") or "")[:200],
            "score": score_text(terms, item["path"], repo.get("description")),
            "stars": repo.get("stargazers_count"), "pushed": repo.get("pushed_at"),
            "url": item["html_url"],
        })
    return out, None


def rank(cands):
    # Higher score first; then stars (weak signal, shown but not decisive); then name.
    return sorted(cands, key=lambda c: (-c["score"], -(c["stars"] or 0), c["name"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query")
    ap.add_argument("--index", default=os.environ.get("SKILL_INDEX", ""), help="path to library.sqlite")
    ap.add_argument("--github", action="store_true", help="also search GitHub (uses GITHUB_TOKEN)")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    terms = tokens(a.query)
    if not terms:
        ap.error("query has no usable terms")
    cands = local_candidates(a.index, terms)
    notes = []
    if a.github:
        gh, err = github_candidates(terms, os.environ.get("GITHUB_TOKEN"))
        cands += gh
        if err:
            notes.append(err)
    top = rank(cands)[: a.limit]

    if a.json:
        print(json.dumps({"query": a.query, "results": top, "notes": notes}, indent=2))
        return 0
    if not top:
        print("No matching skills found." + (f" ({'; '.join(notes)})" if notes else ""))
        return 1
    for i, c in enumerate(top, 1):
        meta = [c["source"]]
        if c.get("license"):
            meta.append(c["license"])
        if c.get("pushed"):
            meta.append("pushed " + c["pushed"][:10])
        print(f"{i}. {c['name']}  [{' | '.join(meta)}]")
        print(f"   {c['path']}")
        if c["description"]:
            print(f"   {c['description']}")
    for n in notes:
        print(f"note: {n}")
    print("\nNothing was installed. Reply with the number(s) you want to install.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
