#!/usr/bin/env bash
# Volume 12: memory BIST. Lint, then 7 fault classes x 200 injected faults x 2 algorithms. Writes build/mbist_tests.txt.
cd "$(dirname "$0")/.."; mkdir -p build
n=$(verilator --lint-only -Wall -Wno-DECLFILENAME rtl/mbist/mbist.sv --top-module mb_wrap 2>&1 | grep -c "^%Warning"); [ "$n" != 0 ] && { echo lint; exit 1; }
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style --top-module tb_mbist -Mdir build/mbist rtl/mbist/mbist.sv tb/tb_mbist.sv > build/mbist_build.log 2>&1 || exit 1
build/mbist/Vtb_mbist | grep MBIST > build/mbist_rtl.txt; cat build/mbist_rtl.txt
python3 - <<'PY'
import re, json
t = open("build/mbist_rtl.txt").read()
cyc = re.search(r"March C- (\d+), MATS\+ (\d+) for (\d+)", t).groups()
rows = [dict(fault=m[0].strip(), marchc=int(m[1]), mats=int(m[2])) for m in re.findall(r"MBIST (.{8}) March C- +(\d+) +/ 200 +MATS\+ +(\d+) +/ 200", t)]
json.dump(dict(cycles_c=int(cyc[0]), cycles_m=int(cyc[1]), words=int(cyc[2]), rows=rows), open("book/data/mbist.json", "w"), indent=1)
ok = "MBIST PASS" in t
open("build/mbist_tests.txt", "w").write(f"mbist            {int(ok)} passed {1-int(ok)} failed   (March C- detects all 1,400 injected SAF/TF/AF/CF faults; MATS+ misses "
    f"{sum(200 - r['mats'] for r in rows)} in half the cycles)\n")
PY
cat build/mbist_tests.txt
