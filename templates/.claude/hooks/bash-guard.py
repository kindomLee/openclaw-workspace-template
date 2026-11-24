#!/usr/bin/env python3
"""PreToolUse(Bash) hook: block commands that skip git hooks.

Blocks `--no-verify`, `git commit -n`, `-c core.hooksPath=…`,
`git config core.hooksPath <value>`, and `HUSKY=0` / `SKIP=` in front of git.
A failing hook should be fixed, not skipped. On a hit it exits 2 with the reason
on stderr (Claude Code shows it to the model, which retries); otherwise exit 0,
silent. Applies to cron `claude -p` runs too.

Only commands run by the local shell are parsed: a quoted string
(`ssh host '…'`, `bash -c '…'`) is one argument and not looked into, and
heredoc bodies (commit messages) are ignored.
"""
from __future__ import annotations

import json
import re
import shlex
import sys

OPERATORS = "();<>|&\n"
NAIVE_SEGMENT = re.compile(r"&&|\|\||[;|\n]|\$\(|`")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(?=\n|$)", re.S)
WRAPPERS = {"sudo", "command", "nohup", "time", "env", "exec"}
SKIP_HOOK_ENV = re.compile(r"^(HUSKY=0|SKIP=)")


def segments(command: str) -> list[list[str]]:
    """Split into words (quote-aware), then into commands at ; && || | ( ) newline."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=OPERATORS)
    lexer.whitespace, lexer.whitespace_split = " \t\r", True
    try:
        tokens = list(lexer)
    except ValueError:  # unbalanced quotes: fall back to a rough split, err on blocking
        return [s.split() for s in NAIVE_SEGMENT.split(command)]
    out, cur = [], []
    for tok in tokens:
        if tok and set(tok) <= set(OPERATORS):
            out.append(cur)
            cur = []
        else:
            cur.append(tok)
    return [s for s in out + [cur] if s]


def hook_bypass(words: list[str]) -> str | None:
    if any(SKIP_HOOK_ENV.match(w) for w in words) and "git" in words:
        return "HUSKY=0 / SKIP="
    while words and (re.match(r"^\w+=", words[0]) or words[0] in WRAPPERS):
        words = words[1:]
    if not words or words[0] != "git":
        return None
    if "--no-verify" in words:
        return "--no-verify"
    if any(w.startswith("core.hooksPath=") for w in words):
        return "-c core.hooksPath="
    rest = words[1:]
    while rest and rest[0] in ("-c", "-C"):
        rest = rest[2:]
    if rest[:1] == ["config"] and "core.hooksPath" in rest[:-1]:
        return "git config core.hooksPath <value>"
    if rest and rest[0] == "commit":
        # In a short-option cluster, n only means --no-verify before an option
        # that takes a value (-m msg, the u of -uno, …).
        for w in rest[1:]:
            if re.fullmatch(r"-[a-zA-Z]+", w):
                flags = re.split(r"[mFCctuS]", w[1:], maxsplit=1)[0]
                if "n" in flags:
                    return "git commit -n"
    return None


def check(command: str) -> str | None:
    for words in segments(HEREDOC.sub("", command)):
        if hit := hook_bypass(words):
            return (f"[bash-guard] Do not skip git hooks ({hit}). If a hook fails, fix what makes "
                    "it fail; if you can't, stop and report.")
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    message = check((payload.get("tool_input") or {}).get("command") or "")
    if message:
        print(message, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
