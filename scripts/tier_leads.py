#!/usr/bin/env python3
"""Turn a Clay table export into a deduplicated, tiered send-ready lead file.

Usage: python3 tier_leads.py CLAY_EXPORT.csv OUT.csv

Keeps rows whose "Email Classification" starts with TIER, dedupes on the
selected email, and writes one row per lead with its tier so the sending
tool can treat named buyers, non-buyers and shared inboxes differently.
"""
import csv, sys

src, out = sys.argv[1], sys.argv[2]
# Clay exports can carry stray whitespace or newlines in header names.
rows = [{k.strip(): (v or "").strip() for k, v in r.items()}
        for r in csv.DictReader(open(src, encoding="utf-8-sig"))]

def tier(r):
    c = r["Email Classification"]
    if c.startswith("TIER 1"):
        return "Tier 1 - named buyer" if r.get("Buyer Classification") == "BUYER" else "Tier 1b - named non-buyer"
    return "Tier 2 - shop inbox" if "SHOP" in c else "Tier 2 - role inbox"

seen, leads = set(), []
for r in rows:
    email = r["Email Selection Logic"].lower()
    if not r["Email Classification"].startswith("TIER") or not email or email in seen:
        continue
    seen.add(email)
    named = r["Email Classification"].startswith("TIER 1")
    leads.append({
        "email": email,
        "first_name": r["First Name People"] if named else "",
        "last_name": r["Last Name People"] if named else "",
        "company_name": r["Name"],
        "website": r["Domain"],
        "tier": tier(r),
        "title": r["Title People"] if named else "",
        "state": r.get("State or Province", ""),
        "fit_line": r["Response"],
    })

with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(leads[0].keys()))
    w.writeheader(); w.writerows(leads)
print(len(rows), "rows in,", len(leads), "send-ready leads out")
