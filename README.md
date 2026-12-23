# claude-setup

The parts of my coding agent setup that keep output from reading as AI slop and make the agent prove its work before it says it's done. It installs for Claude Code or Codex.

## What's here

| Path | What it does |
| --- | --- |
| `AGENTS.md` | Global rules for scope, verification, data checks and the end-of-turn status line. Merge the sections you want into your own. |
| `CLAUDE.md` | Imports `AGENTS.md` and adds the rules that only apply to Claude Code. |
| `TROPES.md` | The catalog of AI writing patterns to avoid. `AGENTS.md` points the agent at it before it writes anything. |
| `output-styles/direct.md` | Output style with a 150-word default, no recaps, no filler. In Claude Code, turn it on with `/output-style` or `"outputStyle": "Direct"`. |
| `hooks/prose-check.sh` | After every edit, scans the new lines for em-dashes, banned vocabulary, "X, not Y" and similar, and feeds the hits back to the agent. Nothing is blocked. |
| `hooks/outbound-text.sh` | Before a shell command, denies `git add -A`, AI attribution and prose tells in commit messages and `gh pr` / `glab mr` descriptions, and unvetted perf numbers in those descriptions. A prose hit only blocks once, so a false positive costs one retry. |
| `hooks/lib/prose-rules.sh` | The regex rules both hooks share. Add a rule when you catch yourself correcting the same phrase twice. |
| `hooks/lib/cmd-actions.py` | Works out which git and PR actions a command runs, so a `grep` for "git add -A" isn't mistaken for one. |
| `hooks/test.sh` | Regression cases for both hooks. Run it after changing a rule. |
| `skills/writing-tests` | Which tests earn their pipeline time, and the checks a test passes before it stays. |
| `skills/tidy` | Cheap per-commit cleanup of the staged diff. Claude Code runs it as a forked Sonnet subagent. |
| `skills/diagnosing-bugs` | A debugging loop that starts with one command that fails on the bug. Adapted from [mattpocock/skills](https://github.com/mattpocock/skills). |
| `skills/benchmark-checklist` | Seven questions a perf number has to survive before it goes in a PR or reply. |
| `skills/efficient-fable` | Claude Code only. When delegating to a subagent pays off, which model to give it, and how to vet what comes back. |
| `agents/` | Two review subagents: correctness, and test coverage in both directions (missing tests and tests to delete). |
| `commands/reflect.md` | Claude Code only. `/reflect` reviews a session for corrections worth turning into a hook or a rule. |

## Install

```bash
git clone git@github.com:dgsienko/claude-setup.git
cd claude-setup
./install.py claude   # or codex
```

By default the installer never overwrites a file you already have. The new version goes next to yours as `NAME.new` for you to merge. When you pull an update, `--force` overwrites everything except your instructions and settings (`AGENTS.md`, `CLAUDE.md` and `settings.json` for Claude Code, `AGENTS.md` and `hooks.json` for Codex).

Codex skips new hooks until you trust them, so run `/hooks` there afterwards.

The installer and hooks need Python 3.9 or later, and the hooks also need `jq`. Run `hooks/test.sh` to check them.

## What each agent gets

| | Claude Code | Codex |
| --- | --- | --- |
| Rules | `~/.claude/CLAUDE.md`, which imports `AGENTS.md` | `~/.codex/AGENTS.md`, with the output style added at the end |
| Skills | `~/.claude/skills` | `~/.agents/skills`, without `efficient-fable` |
| Hooks | `settings.json` | `hooks.json` |
| Review agents | `~/.claude/agents` | `~/.codex/agents`, converted to TOML |
| `/reflect` | yes | no, it reads Claude Code's transcripts and memory |

For another agent, `AGENTS.md` and `TROPES.md` are plain markdown, and the skills follow the [Agent Skills](https://agentskills.io) format. [Cursor](https://cursor.com/docs/skills) also reads `~/.agents/skills`. Change the `~/.claude` paths in anything you copy by hand.

## Tuning it

The prose rules hold my preferences, American spelling included. Edit `hooks/lib/prose-rules.sh` to match yours and rerun `hooks/test.sh`. Run `test_install.py` after changing the installer. `efficient-fable` names models and cost figures from late 2026, so adjust those to whatever you run.
