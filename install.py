#!/usr/bin/env python3
"""Install this setup for Claude Code or Codex.

Usage: ./install.py claude|codex [--force]

A file you already have with different content is left alone, and the new version
is written next to it as NAME.new. --force overwrites those files, apart from
your instructions and settings, which you always merge by hand.
"""

import argparse
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLAUDE_ONLY_SKILLS = {"efficient-fable"}


def sources(*names: str) -> list[Path]:
    found = []
    for name in names:
        path = REPO / name
        found += [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
    return [p for p in found if not p.name.startswith(".") and "__pycache__" not in p.parts]


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    _, header, body = text.split("---\n", 2)
    pairs = (line.split(": ", 1) for line in header.splitlines())
    return {key: value.strip('"') for key, value in pairs}, body.lstrip()


def for_codex(files: dict[Path, str]) -> dict[Path, str]:
    return {
        path: text.replace(".claude/skills/", ".agents/skills/").replace(".claude/", ".codex/")
        for path, text in files.items()
    }


def codex_agent(text: str) -> str:
    """A Claude Code agent as a Codex TOML agent. JSON strings are valid TOML strings."""
    meta, body = split_frontmatter(text)
    fields = {"name": meta["name"], "description": meta["description"], "developer_instructions": body}
    return "".join(f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in fields.items())


def claude_files(home: Path) -> tuple[dict[Path, str], dict[Path, str]]:
    root = home / ".claude"
    names = ("TROPES.md", "hooks", "skills", "agents", "commands", "output-styles")
    files = {root / p.relative_to(REPO): p.read_text() for p in sources(*names)}
    return files, {
        root / "AGENTS.md": (REPO / "AGENTS.md").read_text(),
        root / "CLAUDE.md": (REPO / "CLAUDE.md").read_text(),
        root / "settings.json": (REPO / "settings.example.json").read_text(),
    }


def codex_files(home: Path) -> tuple[dict[Path, str], dict[Path, str]]:
    root = home / ".codex"
    files = {root / p.relative_to(REPO): p.read_text() for p in sources("TROPES.md", "hooks")}
    for p in sources("skills"):
        if p.relative_to(REPO).parts[1] not in CLAUDE_ONLY_SKILLS:
            files[home / ".agents" / p.relative_to(REPO)] = p.read_text()
    for p in sources("agents"):
        files[root / "agents" / f"{p.stem}.toml"] = codex_agent(p.read_text())

    # Codex has no output styles and doesn't expand @imports, so the style is appended to AGENTS.md.
    _, style = split_frontmatter((REPO / "output-styles/direct.md").read_text())
    hooks = json.loads((REPO / "settings.example.json").read_text())["hooks"]
    # Models that patch through the shell only fire PreToolUse for Bash.
    hooks["PreToolUse"].append({"matcher": "Bash", "hooks": hooks["PostToolUse"][0]["hooks"]})
    yours = {
        root / "AGENTS.md": (REPO / "AGENTS.md").read_text() + "\n" + style,
        root / "hooks.json": json.dumps({"hooks": hooks}, indent=2) + "\n",
    }
    return for_codex(files), for_codex(yours)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("agent", choices=["claude", "codex"])
    parser.add_argument("--force", action="store_true", help="overwrite files that differ, except instructions and settings")
    args = parser.parse_args()

    files, yours = (claude_files if args.agent == "claude" else codex_files)(Path.home())
    written, to_merge = 0, []
    for path, text in {**files, **yours}.items():
        if path.exists() and path.read_text() == text:
            continue
        if path.exists() and (path in yours or not args.force):
            path = path.with_name(path.name + ".new")
            to_merge.append(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        if ".sh" in path.suffixes:
            path.chmod(0o755)
        written += 1

    print(f"Wrote {written} files.")
    if to_merge:
        print("You already had these. Merge each .new file into yours, then delete it:")
        print(*(f"  {path}" for path in to_merge), sep="\n")
    if args.agent == "codex":
        print("Codex skips new hooks until you trust them, so run /hooks in Codex and approve them.")


if __name__ == "__main__":
    main()
