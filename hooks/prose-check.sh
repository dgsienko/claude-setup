#!/usr/bin/env bash
# Flags AI-tell prose patterns in text the agent just wrote: markdown docs,
# docstrings, and code comments alike. Checks only the lines added, so
# pre-existing prose in an edited file stays quiet.
#
# Rules come from ~/.claude/TROPES.md. Findings are
# injected back into the model's context as a nudge; nothing is blocked.
set -uo pipefail
source "$(dirname "$0")/lib/prose-rules.sh"

payload=$(cat)
findings=""

# scan FILE TEXT appends the tells in TEXT to findings, under the file's name.
scan() {
  local file=$1 added=$2 hits
  case "$file" in
    # These hold the patterns themselves, so they always match themselves.
    */prose-check.sh|*/prose-rules.sh|*/hooks/test.sh|*/TROPES.md) return ;;
    # Memory files are internal notes, and the index format requires "— hook".
    */.claude/projects/*/memory/*) return ;;
    # SQL line comments open with "--", which the em-dash stand-in check counts
    # as a dash pair. Strip the marker so the prose after it still gets checked.
    *.sql) added=$(printf '%s\n' "$added" | sed -E 's/^([[:space:]]*)--[[:space:]]?/\1/') ;;
    *.md|*.mdx|*.py|*.ts|*.tsx|*.js|*.jsx|*.go|*.rs|*.tf|*.sh) ;;
    *) return ;;
  esac
  hits=$(prose_findings "$added")
  [ -z "$hits" ] || findings+="$(basename "$file")"$'\n'"$hits"$'\n'
}

patch=$(printf '%s' "$payload" | jq -r '.tool_input.command // empty | select(contains("*** Begin Patch"))')
if [ -n "$patch" ]; then
  # Codex sends every edit as one patch, which can cover several files. Some
  # models call its patch tool, and others run `apply_patch` in the shell, which
  # fires PreToolUse for Bash and no PostToolUse.
  while IFS= read -r file; do
    scan "$file" "$(printf '%s\n' "$patch" | awk -v file="$file" '
      /^\*\*\* (Add|Update|Delete) File: / { current = substr($0, index($0, ": ") + 2); next }
      current == file && /^\+/ { print substr($0, 2) }')"
  done < <(printf '%s\n' "$patch" | sed -nE 's/^\*\*\* (Add|Update) File: //p' | sort -u)
else
  # Claude Code sends one file per call: content for Write, new_string for Edit,
  # a list of replacements for MultiEdit.
  scan "$(printf '%s' "$payload" | jq -r '.tool_response.filePath? // .tool_input.file_path // empty')" \
    "$(printf '%s' "$payload" | jq -r '
      .tool_input.content
      // .tool_input.new_string
      // ([.tool_input.edits[]?.new_string] | join("\n"))
      // empty')"
fi

[ -n "$findings" ] || exit 0

count=$(printf '%s' "$findings" | grep -c '^  ')
message="prose-check: ${count} pattern(s) read as AI-written.

${findings}
Rewrite in a plain human voice before moving on: say what the thing IS, no
em-dashes, no \"X, not Y\" or \"rather than\". Full rules in ~/.claude/TROPES.md. This covers docstrings and code comments, not just docs."

jq -n --arg msg "$message" --arg short "prose-check: ${count} AI-tell pattern(s)" \
  --arg event "$(printf '%s' "$payload" | jq -r '.hook_event_name // "PostToolUse"')" \
  '{systemMessage: $short, hookSpecificOutput: {hookEventName: $event, additionalContext: $msg}}'
