#!/usr/bin/env bash
# Run the account and layout-job API against a local Cloudflare Pages emulator and a fake GitHub.
# Needs node 20+ and wrangler (npm i -g wrangler, or set WRANGLER=/path/to/wrangler).
# usage: bash tools/api/run.sh      (prints "api N passed 0 failed")
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
W="${WRANGLER:-wrangler}"
T="$(mktemp -d)"
trap 'kill $(jobs -p) 2>/dev/null || true; rm -rf "$T"' EXIT
mkdir -p "$T/site"; for f in index login welcome privacy vol1 cert; do echo "<!doctype html><title>$f</title>" > "$T/site/$f.html"; done
cp -r "$REPO/functions" "$REPO/server" "$T/"
cp "$REPO/tools/api/wrangler.test.toml" "$T/wrangler.toml"
cp "$REPO/tools/api/mock.mjs" "$REPO/tools/api/test_api.mjs" "$T/"
export WRANGLER_SEND_METRICS=false NO_PROXY=127.0.0.1,localhost
cd "$T"
"$W" d1 execute atlas --local --file "$REPO/db/schema.sql" >/dev/null
node mock.mjs > mock.log 2>&1 &
"$W" pages dev --ip 127.0.0.1 --port 8788 > dev.log 2>&1 &
for i in $(seq 1 60); do curl -s -o /dev/null http://127.0.0.1:8788/api/health && break; sleep 1; done
node test_api.mjs | tee "$REPO/build/api_tests.txt"
