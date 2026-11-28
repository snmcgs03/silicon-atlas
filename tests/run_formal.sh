#!/usr/bin/env bash
# Volume 4: formal property checking (yosys-smtbmc + z3; pip install z3-solver), mutants, adder equivalence,
# RTL assertions in simulation. Writes build/formal_tests.txt and book/data/formal.json. About 8 minutes.
cd "$(dirname "$0")/.."; mkdir -p build
python3 tools/formal/formal.py | grep -v "^##" | tail -1
