"""Merge enrichment batch results into the spreadsheet.

Usage:
    python3 enrichment/fill_sheet.py            # write filled workbook
    python3 enrichment/fill_sheet.py --status   # show progress / next pending batches

Batches live in enrichment/results/batch_NNNN.json as
    {"start": <0-based index into companies.json>, "rows": [[company, website, phone1, phone2,
      email, contact_name, source_url, confidence], ...]}   (dict rows with those keys also work)
Re-running is safe: the sheet is rebuilt from the original each time, and the run can resume
from any batch across sessions (rate limits / interruptions).
"""
import glob
import json
import os
import sys

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Krishna_skill_test.xlsx")
OUT = os.path.join(HERE, "Krishna_skill_test_filled.xlsx")
BATCH = 25
FIELDS = ["company", "website", "phone1", "phone2", "email", "contact_name", "source_url", "confidence"]


def norm(s):
    return " ".join((s or "").lower().split())


def load_results():
    found = {}
    for path in sorted(glob.glob(os.path.join(HERE, "results", "batch_*.json"))):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for row in data["rows"]:
            if isinstance(row, list):  # compact form: [company, website, phone1, phone2, email, contact, source, conf]
                row = dict(zip(FIELDS, row + [None] * (len(FIELDS) - len(row))))
            found.setdefault(norm(row.get("company")), row)
    return found


def load_pass2():
    """Pass-2 gap-fill results (results2/gap_*.json). Used only to fill fields pass 1 left empty."""
    found = {}
    for path in sorted(glob.glob(os.path.join(HERE, "results2", "gap_*.json"))):
        with open(path, encoding="utf-8") as f:
            for row in json.load(f)["rows"]:
                found.setdefault(norm(row[0]), dict(zip(FIELDS, row)))
    return found


def status(companies, found):
    done = [norm(c) in found for c in companies]
    print(f"{sum(done)}/{len(companies)} companies processed")
    pending = [i for i, d in enumerate(done) if not d]
    starts = [i for i in pending if i == 0 or done[i - 1]]  # start of each unprocessed run
    print("unprocessed runs start at index:", starts[:10], "..." if len(starts) > 10 else "")
    print("run: python3 enrichment/batch_input.py <start> 25   to get the next batch input")


def fill(found, found2=None):
    found2 = found2 or {}
    wb = openpyxl.load_workbook(SRC)
    ws = wb.active
    hdr = {ws.cell(1, c).value: c for c in range(1, ws.max_column + 1)}
    filled = 0
    for r in range(2, ws.max_row + 1):
        name = ws.cell(r, 1).value
        row = found.get(norm(name)) if name else None
        if not row:
            continue
        vals = {
            "Phone 1": row.get("phone1"),
            "Phone 2": row.get("phone2"),
            "Email": row.get("email"),
            "Contact name": row.get("contact_name"),
            "Website": row.get("website"),
        }
        keys = {"Phone 1": "phone1", "Phone 2": "phone2", "Email": "email",
                "Contact name": "contact_name", "Website": "website"}
        row2 = found2.get(norm(name)) or {}
        added = [c for c, v in vals.items() if not v and row2.get(keys[c])]
        for c in added:
            vals[c] = row2[keys[c]]
        for col, v in vals.items():
            if v:
                ws.cell(r, hdr[col]).value = v
        notes = []
        if row.get("confidence") and any(row.get(k) for k in keys.values()):
            notes.append(f"confidence: {row['confidence']}")
        if row.get("source_url"):
            notes.append(f"source: {row['source_url']}")
        if added:
            notes.append(f"2nd pass added {', '.join(added)} (confidence: {row2.get('confidence')}; source: {row2.get('source_url')})")
        elif not any(row.get(k) for k in keys.values()) and row.get("confidence"):
            notes.insert(0, f"confidence: {row['confidence']}")
        if not any(vals.values()):
            notes.insert(0, "no public contact info found")
        ws.cell(r, hdr["Comments"]).value = "; ".join(notes) or None
        filled += 1
    wb.save(OUT)
    print(f"wrote {OUT} ({filled} rows updated)")


if __name__ == "__main__":
    with open(os.path.join(HERE, "companies.json"), encoding="utf-8") as f:
        companies = json.load(f)
    found = load_results()
    if "--status" in sys.argv:
        status(companies, found)
    else:
        fill(found, load_pass2())
        status(companies, found)
