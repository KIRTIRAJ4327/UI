"""Print Exa agent input for pass-2 gap batch: python3 gap_input.py <start> [size=25]"""
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
g = json.load(open(os.path.join(here, "gaps.json"), encoding="utf-8"))
s = int(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 25
rows = []
for x in g[s:s+n]:
    d = {"company": x["company"]}
    d.update({"known_" + k: v for k, v in x["known"].items()})
    rows.append(d)
print(json.dumps({"data": rows}, ensure_ascii=False))
