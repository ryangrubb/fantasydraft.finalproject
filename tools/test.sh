#!/usr/bin/env bash
# Runs every test suite that exists; exits non-zero on any failure.
set -uo pipefail
cd "$(dirname "$0")/.."
export NODE_PATH="${NODE_PATH:-$(npm root -g)}"
fail=0
run() { echo "== $*"; "$@" || fail=1; }

[ -d tests/engine ] && run node --test tests/engine/*.test.js
[ -d tests/pipeline ] && run python3 -m unittest discover -s tests/pipeline -t .

if [ -f tests/fixtures/season-fixture.js ]; then
  export BK_EXTRA_DATA=tests/fixtures/season-fixture.js
fi
BK_OUT=.cache/test-build.html run tools/build.sh
[ -d tests/e2e ] && run node tests/e2e/smoke.js .cache/test-build.html
exit $fail
