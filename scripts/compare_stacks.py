#!/usr/bin/env python3
"""Compare two enrichment workflows on the same companies, joined by domain.

Usage: python3 compare_stacks.py CLAY_EXPORT.csv SAMPLE_WITH_DIY_RESULTS.csv

SAMPLE_WITH_DIY_RESULTS.csv needs: Domain, "DIY email found" (yes/no),
"DIY send-ready" (yes/no). The Clay export needs Domain, Response,
"Lead Qualification Status" and "Email Classification".
"""
import csv, re, sys
from collections import Counter

def rd(path):
    return [{k.strip(): (v or "").strip() for k, v in r.items()}
            for r in csv.DictReader(open(path, encoding="utf-8-sig"))]

def dom(s):
    s = re.sub(r"^https?://", "", s.lower()).split("/")[0]
    return re.sub(r"^www\.", "", s)

clay, sample = rd(sys.argv[1]), {dom(r["Domain"]): r for r in rd(sys.argv[2])}

def fit(r):
    x = r["Response"].lower()
    return "not screened" if not x else ("not a fit" if "not a fit" in x else "fit")

t = Counter()
for r in clay:
    s = sample.get(dom(r["Domain"]))
    if not s:
        continue
    c = r["Email Classification"].startswith("TIER")
    d = s["DIY send-ready"] == "yes"
    key = "both" if c and d else "clay only" if c else "diy only" if d else "neither"
    t[("all", key)] += 1
    t[(fit(r), key)] += 1

for k in sorted(t):
    print(f"{k[0]:>13} | {k[1]:<10} | {t[k]}")
