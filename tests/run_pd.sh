#!/usr/bin/env bash
# Volume 12: synthesise blocks to SKY130 HD, time them, and take the Tiny Tapeout Atlas-8 through gate-level
# simulation, scan insertion and ATPG. Needs yosys, sv2v, iverilog and git (to fetch the cell library once).
# Writes build/pd_tests.txt and book/data/vol12.json.
cd "$(dirname "$0")/.."; mkdir -p build
tools/pd/fetch_pdk.sh || { echo "could not fetch the SKY130 library"; exit 1; }
iverilog -g2012 -o build/tt_rtl tb/tb_tt.v rtl/tt/tt_um_silicon_atlas8.sv rtl/vol0/v0_atlas8.sv && vvp -n build/tt_rtl | grep "TT " | sed 's/^/RTL: /'
python3 tools/pd/asic.py 2>&1 | grep -v "^Warning" | tail -1
