#!/usr/bin/env bash
# Volume 15: models of emerging hardware (numpy, scikit-learn). Writes build/emg_tests.txt, book/data/vol15.json.
cd "$(dirname "$0")/.."; mkdir -p build
python3 tools/emg/emg.py | tail -1
