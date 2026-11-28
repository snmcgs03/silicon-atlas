#!/usr/bin/env bash
# Volume 16: die cost and yield, chiplets, and the quiz bank (book/vol16/90-quizbank.html). Writes build/prac_tests.txt.
cd "$(dirname "$0")/.."; mkdir -p build
python3 tools/prac/prac.py | tail -1
