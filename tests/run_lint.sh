#!/usr/bin/env bash
# Verilator -Wall lint of the whole SoC (core, L1, SoC blocks, PULP IP) with the reviewed waivers in
# lint/waivers.vlt. Any remaining warning fails. Writes build/lint.txt.
cd "$(dirname "$0")/.."; mkdir -p build
out=$(verilator --lint-only -Wall lint/waivers.vlt -f rtl/soc/soc.f --top-module soc_top 2>&1)
n=$(echo "$out" | grep -c "^%Warning")
e=$(echo "$out" | grep "^%Error" | grep -vc "Exiting due to")
echo "$out" | grep -E "^%(Warning|Error)" | head -40
if [ "$n" = 0 ] && [ "$e" = 0 ]; then r="1 passed 0 failed"; else r="0 passed 1 failed"; fi
echo "lint             $r   (Verilator -Wall over rtl/soc/soc.f: $n warnings, $e errors after lint/waivers.vlt)" | tee build/lint.txt
