"""Save a pass-2 Exa result (only rows that found data):
   python3 save2.py <start>  < [[company, website, phone1, phone2, email, contact, source_url, conf], ...]
Company names must belong to gaps.json[start:start+25]."""
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
s = int(sys.argv[1]); rows = json.load(sys.stdin)
n = lambda x: " ".join(x.lower().split())
exp = {n(e["company"]) for e in json.load(open(os.path.join(here, "gaps.json"), encoding="utf-8"))[s:s+25]}
for r in rows:
    assert len(r) == 8 and n(r[0]) in exp, r[0]
json.dump({"start": s, "rows": rows}, open(os.path.join(here, "results2", f"gap_{s:04d}.json"), "w"), ensure_ascii=False)
print("saved", s, len(rows), "rows with data")
