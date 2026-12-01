#!/usr/bin/env python3
"""Volume 17 results: build/dv_tests.txt -> book/data/dv.json (read by <data k="dv:..."/> tags)."""
import json, pathlib, re
REPO = pathlib.Path(__file__).resolve().parents[2]
t = (REPO / "build" / "dv_tests.txt").read_text()
d = {"pass": int(re.search(r"^pass (\d+)", t, re.M).group(1)), "total": int(re.search(r"^total (\d+)", t, re.M).group(1)),
     "cycles": int(re.search(r"^cycles (\d+)", t, re.M).group(1)),
     "bug_mismatches": int(re.search(r"bugcatch PASS (\d+)", t).group(1)),
     "proved": "formal good PROVED" in t, "refuted": "formal bug REFUTED" in t}
(REPO / "book" / "data" / "dv.json").write_text(json.dumps(d, indent=1))
print(d)
