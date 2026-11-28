#!/usr/bin/env bash
# Volume 11: power from gate-level switching activity on SKY130, with and without clock gating.
# Needs the SKY130 library (tools/pd/fetch_pdk.sh), sv2v, yosys, iverilog. Writes build/power_tests.txt, book/data/power.json.
cd "$(dirname "$0")/.."; mkdir -p build
tools/pd/fetch_pdk.sh || exit 1
python3 tools/power/power.py 2>&1 | grep -v "^Warning" | tail -1
