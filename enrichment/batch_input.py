"""Print the Exa agent input rows for a batch: python3 batch_input.py <start> [size]"""
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
names = json.load(open(os.path.join(here, "companies.json"), encoding="utf-8"))
s = int(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 25
print(json.dumps({"data": [{"company": c} for c in names[s:s+n]]}, ensure_ascii=False))
