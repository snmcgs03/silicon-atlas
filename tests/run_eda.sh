#!/usr/bin/env bash
# Volume 13: the algorithms inside EDA tools, run on this repository's netlists (needs the Volume 12 flow first
# for build/pd/sec_secded.json). Writes build/eda_tests.txt and book/data/vol13.json.
cd "$(dirname "$0")/.."; mkdir -p build
[ -f build/pd/sec_secded.json ] || tests/run_pd.sh > /dev/null
python3 tools/eda/eda.py 2>&1 | grep -v "^Warning" | tail -1
