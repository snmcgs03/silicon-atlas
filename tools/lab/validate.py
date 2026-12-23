#!/usr/bin/env python3
"""Validate every Proving Ground problem with the WebAssembly Yosys the browser uses.

For each problem: the reference/solution must get every expected verdict (and meet the gate
target); the starter must NOT. Writes build/lab_validation.txt (the evidence the site shows).
Needs node and `npm install @yowasp/yosys` (set YOWASP=/path/to/node_modules/@yowasp/yosys/gen/bundle.js
or run from a directory where that package resolves).
usage: python3 tools/lab/validate.py
"""
import json, os, pathlib, subprocess, sys
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "book"))
import lab
jobs = lab.validation_set()
tmp = REPO / "build" / "lab"; tmp.mkdir(parents=True, exist_ok=True)
(tmp / "jobs.json").write_text(json.dumps(jobs))
subprocess.run(["node", str(REPO / "tools/lab/validate.mjs"), str(tmp / "jobs.json"), str(tmp / "results.json")],
               check=True, cwd=os.environ.get("YOWASP_DIR", REPO))
res = json.loads((tmp / "results.json").read_text())
target = {p["id"]: p.get("target") for p in lab.PROBLEMS}
bad, ok = [], 0
for r in res:
    met = r["got"] == r["expect"] and (target[r["id"]] is None or (r["cells"] is not None and r["cells"] <= target[r["id"]]))
    if r["what"] == "solution" and not met: bad.append(f"{r['id']}: solution got {r['got']} cells={r['cells']} {r['tail']}")
    if r["what"] == "starter" and met: bad.append(f"{r['id']}: starter already passes")
    ok += (r["what"] == "solution" and met)
n = len(lab.PROBLEMS)
lines = [f"problems {n}", f"solutions_pass {ok}", f"starters_fail {sum(1 for r in res if r['what'] == 'starter') - sum(1 for b in bad if 'starter' in b)}",
         f"mutants {sum(len(p.get('mutants', [])) for p in lab.PROBLEMS)}", f"result {'PASS' if not bad else 'FAIL'}"] + bad
(REPO / "build" / "lab_validation.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines)); sys.exit(1 if bad else 0)
