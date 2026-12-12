"""Claude Code PreToolUse hook: blocks pushes to main and force pushes.

Exit code 2 blocks the tool call; the message on stderr goes back to Claude.

The command is split into simple commands (at &&, ||, ;, |, newlines, ...) and
only the arguments of `git push` are checked, so "main" elsewhere in the line
(e.g. `gh pr create --base main`) does not matter. This guards against mistakes,
not against someone who deliberately obfuscates a push.
"""

import json
import re
import shlex
import subprocess
import sys

OPERATORS = "();<>|&\n"
SHELLS = {"bash", "sh", "zsh"}
MAIN_REFS = {"main", "heads/main", "refs/heads/main"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}

FORCE = "force pushes are not allowed."
TO_MAIN = "no pushes to main. Push a feature branch and open a PR."
ON_MAIN = "you are on main. Create a feature branch first."


def split_commands(command: str) -> list[list[str]]:
    """Split a shell line into simple commands. Raises ValueError on bad quoting."""
    lexer = shlex.shlex(
        command.replace("\\\n", " "), posix=True, punctuation_chars=OPERATORS
    )
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""

    commands: list[list[str]] = [[]]
    for token in lexer:
        if set(token) <= set(OPERATORS):
            commands.append([])
        else:
            commands[-1].append(token)
    return [words for words in commands if words]


def git_args(words: list[str]) -> list[str]:
    """Return [subcommand, *args] if the words run git, otherwise []."""
    if "git" not in words:
        return []
    args = words[words.index("git") + 1 :]
    while args and args[0].startswith("-"):
        args = args[2:] if args[0] in GIT_OPTIONS_WITH_VALUE else args[1:]
    return args


def is_force(arg: str) -> bool:
    if arg.startswith("--"):
        return arg.startswith("--force") or arg == "--mirror"
    if arg.startswith("-"):
        # Combined short flags such as -uf; text after -o is that option's value.
        return "f" in arg.split("o")[0]
    return arg.startswith("+")


def check_push(args: list[str], on_main: bool) -> str | None:
    if any(is_force(arg) for arg in args):
        return FORCE
    positionals = [arg for arg in args if not arg.startswith("-")]
    destinations = [ref.split(":")[-1] for ref in positionals]
    if "--all" in args or MAIN_REFS.intersection(destinations):
        return TO_MAIN
    if on_main:
        return ON_MAIN
    return None


def check(command: str, on_main: bool) -> str | None:
    """Return why the command is blocked, or None if it is allowed."""
    try:
        commands = split_commands(command)
    except ValueError:
        # Unparseable (e.g. unbalanced quote): be strict about anything push-like.
        if re.search(r"\bgit\b.*\bpush\b", command, re.DOTALL) and (
            on_main or re.search(r"\bmain\b|\s--force|\s-f\b|\s\+\S", command)
        ):
            return "could not parse this push command. Run the push on its own."
        return None

    for words in commands:
        if words[0] in SHELLS and "-c" in words[:-1]:
            reason = check(words[words.index("-c") + 1], on_main)
            if reason:
                return reason
        args = git_args(words)
        if not args:
            continue
        if args[0] in ("switch", "checkout") and args[-1] == "main":
            on_main = True
        elif args[0] == "push":
            reason = check_push(args[1:], on_main)
            if reason:
                return reason
    return None


def current_branch() -> str:
    return subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()


def main() -> None:
    data = json.load(sys.stdin)
    command = data.get("tool_input", {}).get("command", "")

    if "push" not in command:
        sys.exit(0)

    reason = check(command, on_main=current_branch() == "main")
    if reason:
        print(f"Blocked: {reason}", file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
