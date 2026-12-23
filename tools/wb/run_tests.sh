#!/usr/bin/env bash
# Workbench engine tests: every example's checks, ATPG, STA, March, LFSR, diagnosis. Writes build/wb_tests.txt
set -e
cd "$(dirname "$0")/../.."
mkdir -p build
command -v yosys >/dev/null || export YOSYS=yowasp-yosys
node tools/wb/test_engine.js
