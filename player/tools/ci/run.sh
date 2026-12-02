#!/usr/bin/env bash
# Runs a command with its output shown as usual. On GitHub, when the command fails (or prints
# errors), the end of its output also becomes an annotation of the run: anyone can read a public
# repository's annotations without signing in, while its logs need a GitHub account.
#   tools/ci/run.sh godot --headless --path . --import
# RUN_LOG=FILE     keeps the output in FILE as well (for a later check of what it says).
# RUN_DONE_IF=FILE an abort (exit code 134) while the program closes counts as success when FILE
#                  is there and no export failed: the work is done by then (an import's class
#                  cache, an exported program); the abort is reported as a warning.
set -uo pipefail
log=${RUN_LOG:-$(mktemp)}
"$@" 2>&1 | tee "$log"
status=${PIPESTATUS[0]}
done_anyway=0
if [ "$status" -eq 134 ] && [ -n "${RUN_DONE_IF:-}" ] && [ -s "$RUN_DONE_IF" ] &&
	! grep -q -E 'Project export for preset .* failed|Cannot export project' "$log"; then
	done_anyway=1
	echo "run.sh: $(basename "$1") aborted while closing, after its work was done ($RUN_DONE_IF is there): carrying on"
fi
if [ -n "${GITHUB_ACTIONS:-}" ]; then
	escape() { sed -e 's/%/%25/g' -e 's/\r/%0D/g' | cut -c1-400 | awk 'BEGIN { ORS = "%0A" } { print }'; }
	name=$(basename "$1")
	name=${name//[:,]/ }
	if [ "$done_anyway" = 1 ]; then
		echo "::warning title=$name aborted while closing (its work was done)::$(tail -n 40 "$log" | escape)"
	elif [ "$status" -ne 0 ]; then
		echo "::error title=$name exited with $status::$(tail -n 80 "$log" | escape)"
	elif grep -q -E '^(ERROR|SCRIPT ERROR|USER ERROR):' "$log"; then
		echo "::warning title=$name printed errors::$(grep -A2 -E '^(ERROR|SCRIPT ERROR|USER ERROR):' "$log" | head -n 60 | escape)"
	fi
fi
[ -n "${RUN_LOG:-}" ] || rm -f "$log"
[ "$done_anyway" = 1 ] && exit 0
exit "$status"
