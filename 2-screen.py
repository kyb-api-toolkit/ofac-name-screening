#!/usr/bin/env python3
"""Screen a name against the OFAC SDN list, offline, with no dependencies.

Downloads sdn.csv and alt.csv from the US Treasury, then scores a name against
every primary name and every alias. Standard library only.

    python3 screen.py "Acme Trading LLC"
    python3 screen.py --refresh "Acme Trading LLC"   # re-download the lists first

A match here is a lead, not a finding. Same-name people exist. Read the output,
check the identifiers, then look at the full record.
"""
import argparse
import csv
import os
import re
import sys
import unicodedata
import urllib.request
from difflib import SequenceMatcher

SDN_URL = "https://www.treasury.gov/ofac/downloads/sdn.csv"
ALT_URL = "https://www.treasury.gov/ofac/downloads/alt.csv"
HERE = os.path.dirname(os.path.abspath(__file__))


def norm(name):
    """Upper-case, strip accents and punctuation, collapse spaces."""
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = re.sub(r"[^A-Za-z0-9 ]", " ", name.upper())
    return re.sub(r"\s+", " ", name).strip()


def fetch(url, path):
    print(f"downloading {url}", file=sys.stderr)
    req = urllib.request.Request(url, headers={"User-Agent": "ofac-screen-example/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
        f.write(r.read())


def load(refresh=False):
    sdn = os.path.join(HERE, "sdn.csv")
    alt = os.path.join(HERE, "alt.csv")
    if refresh or not (os.path.exists(sdn) and os.path.exists(alt)):
        fetch(SDN_URL, sdn)
        fetch(ALT_URL, alt)

    entries = {}   # ent_num -> dict
    with open(sdn, encoding="latin-1", newline="") as f:
        for row in csv.reader(f):
            if len(row) < 12:
                continue
            ent = {
                "ent_num": row[0].strip(),
                "name": row[1].strip().strip('"'),
                "type": row[2].strip(),
                "program": row[3].strip(),
                "title": row[4].strip(),
                "vessel_info": row[8].strip(),
                "remarks": row[11].strip(),
            }
            entries[ent["ent_num"]] = ent

    aliases = []   # (ent_num, kind, name)
    with open(alt, encoding="latin-1", newline="") as f:
        for row in csv.reader(f):
            if len(row) < 4:
                continue
            aliases.append((row[0].strip(), row[2].strip(), row[3].strip().strip('"')))

    return entries, aliases


def candidates(entries, aliases):
    for ent_num, ent in entries.items():
        yield ent_num, "primary", ent["name"]
    for ent_num, kind, name in aliases:
        if ent_num in entries and name and name != "-0-":
            yield ent_num, kind, name


def score(a, b):
    """Blend of whole-string and token-level similarity, 0..1."""
    whole = SequenceMatcher(None, a, b).ratio()
    ta, tb = set(a.split()), set(b.split())
    token = len(ta & tb) / max(len(ta | tb), 1)
    return round(0.6 * whole + 0.4 * token, 3)


def screen(query, entries, aliases, top=8, threshold=0.62):
    q = norm(query)
    hits = {}
    for ent_num, kind, name in candidates(entries, aliases):
        n = norm(name)
        if not n:
            continue
        # cheap gate before the expensive ratio
        if abs(len(n) - len(q)) > max(6, len(q) * 0.6):
            continue
        s = score(q, n)
        if s < threshold:
            continue
        cur = hits.get(ent_num)
        if cur is None or s > cur["score"]:
            hits[ent_num] = {"score": s, "matched": name, "kind": kind}
    out = sorted(hits.items(), key=lambda kv: kv[1]["score"], reverse=True)[:top]
    return [(entries[ent_num], info) for ent_num, info in out]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("name")
    ap.add_argument("--refresh", action="store_true", help="re-download the lists first")
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--threshold", type=float, default=0.62)
    args = ap.parse_args()

    entries, aliases = load(args.refresh)
    results = screen(args.name, entries, aliases, args.top, args.threshold)

    print(f"query: {args.name}")
    print(f"list: {len(entries)} SDN entries, {len(aliases)} alternate names")
    if not results:
        print("no candidates above the threshold. That is not clearance: try other spellings,")
        print("transliterations, and the person's identifiers before you decide anything.")
        return
    for ent, info in results:
        print()
        print(f"score {info['score']:.3f}  matched as {info['kind']}: {info['matched']}")
        print(f"  entry {ent['ent_num']}  {ent['name']}  ({ent['type'] or 'entity'})")
        print(f"  program: {ent['program']}")
        if ent["title"] not in ("", "-0-"):
            print(f"  title: {ent['title']}")
        if ent["vessel_info"] not in ("", "-0-"):
            print(f"  vessel: {ent['vessel_info']}")
        if ent["remarks"] not in ("", "-0-"):
            print(f"  remarks: {ent['remarks'][:400]}")
    print()
    print("A score is a sorting aid, not a decision. Confirm with date of birth, country,")
    print("passport or registration number, and address before calling anything a match.")


if __name__ == "__main__":
    main()
