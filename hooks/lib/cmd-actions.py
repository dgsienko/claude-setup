"""Print which of these actions a shell command runs, space-separated: `commit`,
`add-all`, and `pr` for a `gh pr` or `glab mr` that creates or edits one.

Text that only mentions one (a grep pattern, a heredoc body, a commit message)
doesn't count. A command that can't be parsed falls back to matching its raw
text, so the hook still checks it.
"""

import re
import shlex
import sys
from itertools import takewhile

HEREDOC = re.compile(r"(?<!<)<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(?:(.*?)\n)??\s*\2(?=\n|$|\))", re.S)
# A `$(...)` body, with up to one level of parentheses inside it.
SUBSTITUTION = re.compile(r"\$\(((?:[^()]|\([^()]*\))*)\)")
SHELLS = {"bash", "sh", "zsh"}
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "!", "{"}
WRAPPERS = {"command", "env", "exec", "nohup", "poetry", "rtk", "sudo", "time", "timeout", "uv", "xargs"}
TOOLS = {"git", "gh", "glab"}
VALUE_FLAGS = {"-C", "-c", "-R", "--repo", "--git-dir", "--work-tree"}
PR_COMMANDS = (["pr", "create"], ["pr", "edit"], ["mr", "create"], ["mr", "update"])
RAW = {
    "commit": r"git(\s+-C\s+\S+)?\s+commit",
    "add-all": r"git(\s+-C\s+\S+)?\s+add\s+(-A|--all|\.)(\s|$)",
    "pr": r"gh\s+pr\s+(create|edit)|glab\s+mr\s+(create|update)",
}


def heredoc(match: re.Match) -> str:
    """Drop a heredoc's body unless a shell runs it."""
    opener = match.string[: match.start()].rsplit("\n", 1)[-1]
    runs = re.search(r"(?<![\w.-])(bash|sh|zsh)(?=\s|$)[^|;&]*$", opener)
    runs = runs or re.search(r"\|\s*(bash|sh|zsh)\b", match.group(3))
    return match.group(3) + ("\n" + (match.group(4) or "") if runs else "")


def simple_commands(cmd: str, depth: int = 0) -> list[list[str]]:
    text = HEREDOC.sub(heredoc, cmd).replace("\\\n", " ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";|&()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    groups: list[list[str]] = [[]]
    for token in lexer:
        if re.fullmatch(r"[;|&()\n]+", token):
            groups.append([])
        else:
            groups[-1].append(token)

    out = []
    for words in groups:
        if depth < 2:
            for word in words:
                for inner in SUBSTITUTION.findall(word):
                    out += simple_commands(inner, depth + 1)
        while words and (words[0] in KEYWORDS or re.match(r"\w+=", words[0])):
            words = words[1:]
        if words and words[0] in WRAPPERS:
            start = next((i for i, w in enumerate(words) if w in TOOLS | SHELLS), len(words))
            words = words[start:]
        if not words:
            continue
        words[0] = words[0].rsplit("/", 1)[-1]
        script = next((i + 1 for i, w in enumerate(words) if re.fullmatch(r"-\w*c", w)), None)
        if words[0] in SHELLS and script and script < len(words) and depth < 2:
            out += simple_commands(words[script], depth + 1)
        else:
            out.append(words)
    return out


def positionals(words: list[str]) -> list[str]:
    out, skip = [], False
    for word in words[1:]:
        if skip:
            skip = False
        elif word in VALUE_FLAGS:
            skip = True
        elif not word.startswith("-"):
            out.append(word)
    return out


def actions(words: list[str]) -> set[str]:
    words = list(takewhile(lambda word: not word.startswith("#"), words))
    if not words:
        return set()
    tool, args = words[0], positionals(words)
    if tool == "git" and args[:1] == ["commit"]:
        return {"commit"}
    if tool == "git" and args[:1] == ["add"] and {"-A", "--all", "."} & set(words[words.index("add") :]):
        return {"add-all"}
    if tool in {"gh", "glab"} and args[:2] in PR_COMMANDS:
        return {"pr"}
    return set()


def main() -> None:
    cmd = sys.stdin.read()
    try:
        found = set().union(*map(actions, simple_commands(cmd)))
    except ValueError:
        found = {name for name, pattern in RAW.items() if re.search(pattern, cmd)}
    print(*sorted(found))


main()
