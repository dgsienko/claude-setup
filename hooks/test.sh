#!/usr/bin/env bash
# Regression cases for the hooks in this directory. Each feeds a hook the JSON
# Claude Code or Codex sends and checks what comes back.
#
# Usage: ~/.claude/hooks/test.sh   (exit 1 and a FAIL line per broken case)
set -uo pipefail

hooks=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
export XDG_CONFIG_HOME="$T/config"

failed=0
check() {
  local name=$1 want=$2 got=$3
  if [[ -z $want && -n $got ]] || [[ -n $want && $got != *"$want"* ]]; then
    echo "FAIL $name: want ${want:-nothing}, got: ${got:0:200}"
    failed=1
  fi
}
run() { local hook=$1; shift; jq -n "$@" | "$hooks/$hook" 2>&1; }

# prose-check: written files get the tells; memory files are exempt.
check "prose: AI vocabulary" "AI vocabulary" "$(run prose-check.sh '{tool_input:{file_path:"/x/a.md",content:"We leverage the cache."}}')"
check "prose: British spelling" "British spelling" "$(run prose-check.sh '{tool_input:{file_path:"/x/a.md",content:"Keeps the behaviour."}}')"
check "prose: clean text" "" "$(run prose-check.sh '{tool_input:{file_path:"/x/a.md",content:"Reads the config once at startup."}}')"
check "prose: memory exempt" "" "$(run prose-check.sh --arg f "$HOME/.claude/projects/p/memory/MEMORY.md" '{tool_input:{file_path:$f,content:"- [a](a.md) — b"}}')"

# prose-check on a Codex patch: only added lines count, in every file it covers.
patch=$'*** Begin Patch\n*** Update File: a.md\n@@\n We leverage the cache.\n-Keeps the colour.\n+Reads the config.\n*** Add File: b.md\n+Keeps the behaviour.\n*** End Patch'
got=$(run prose-check.sh --arg p "$patch" '{tool_name:"apply_patch",tool_input:{command:$p}}' | jq -r '.hookSpecificOutput.additionalContext')
check "prose: patch, added line in the second file" $'b.md\n  British spelling (use American): Keeps the behaviour.' "$got"
check "prose: patch, context and removed lines ignored" "1 pattern(s)" "$got"
got=$(run prose-check.sh --arg p "apply_patch <<'EOF'"$'\n'"$patch"$'\nEOF' '{hook_event_name:"PreToolUse",tool_name:"Bash",tool_input:{command:$p}}' | jq -r '.hookSpecificOutput | "\(.hookEventName) \(.additionalContext)"')
check "prose: patch run in the shell" "PreToolUse prose-check: 1 pattern(s)" "$got"
check "prose: patch to TROPES.md at the root exempt" "" "$(run prose-check.sh '{tool_name:"apply_patch",tool_input:{command:"*** Begin Patch\n*** Update File: TROPES.md\n@@\n+leverage\n*** End Patch"}}')"

# outbound-text: commit and PR text, plus staging rules.
cmd() { run outbound-text.sh --arg c "$1" '{tool_input:{command:$c}}' | jq -r '.hookSpecificOutput.permissionDecisionReason // empty'; }
for c in 'git add -A' 'git -C /x add -A' 'poetry run git add -A' 'if true; then X=1 git add -A; fi' \
  'bash -lc "cd x && git add -A"' 'out="$(cd x && git add -A)"' $'git add -A # don\'t wait' \
  $'bash <<\'EOF\'\ngit add -A\nEOF' $'cat <<\'EOF\' | bash\ngit add -A\nEOF' \
  $'cat >a.md <<EOF\nEOF\ngit add -A\ncat >b.md <<EOF\nx\nEOF'; do
  check "outbound: runs add -A: $c" "stage files by name" "$(cmd "$c")"
done
for c in 'git add src/a.py' 'git -C . add a.py' 'git add a.py # by name, not -A' 'grep -rn "git add -A" docs' \
  'git commit -m "$(date) stop using git add -A"' $'cat >n.md <<\'EOF\'\nDon\'t run git add -A\nEOF' \
  $'cat >x.sh <<\'EOF\'\ngit add -A\nEOF'; do
  check "outbound: doesn't run add -A: $c" "" "$(cmd "$c")"
done
check "outbound: AI trailer" "AI attribution" "$(cmd $'git commit -m "Fix\n\nCo-Authored-By: Claude <noreply@anthropic.com>"')"
check "outbound: grep pattern is not prose" "" "$(cmd 'grep -nE "—| -- |rather than" x.md; git commit -m "Fix filter" -- a.py')"
check "outbound: British in PR" "British spelling" "$(cmd 'gh pr edit 1 --body "Keeps the colour"')"
check "outbound: British in MR" "British spelling" "$(cmd 'glab mr update 1 --description "Keeps the colour"')"
check "outbound: retry passes" "" "$(cmd 'gh pr edit 1 --body "Keeps the colour"')"
check "outbound: perf claim in PR" "benchmark-checklist" "$(cmd "gh pr edit 1 --body \"Runs drop from 276s to 181s. $$\"")"
check "outbound: count is not perf" "" "$(cmd 'gh pr edit 1 --body "Adds 3 columns to the export"')"
check "outbound: perf in commit passes" "" "$(cmd 'git commit -m "Cut runtime from 276s to 181s" -- a.py')"

[[ $failed == 0 ]] && echo "all hook tests pass"
exit $failed
