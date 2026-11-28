"""Claude Code PreToolUse hook: blocks pushes to main and force pushes.

Exit code 2 blocks the tool call; the message on stderr goes back to Claude.
"""

import json
import re
import subprocess
import sys

data = json.load(sys.stdin)
command = data.get("tool_input", {}).get("command", "")

if not re.search(r"\bgit\s+push\b", command):
    sys.exit(0)

if re.search(r"(\s--force\b|\s-f\b|\s--force-with-lease\b|\s\+\S)", command):
    print("Blocked: force pushes are not allowed.", file=sys.stderr)
    sys.exit(2)

if re.search(r"\bmain\b", command):
    print(
        "Blocked: no pushes to main. Push a feature branch and open a PR.",
        file=sys.stderr,
    )
    sys.exit(2)

branch = subprocess.run(
    ["git", "rev-parse", "--abbrev-ref", "HEAD"],
    capture_output=True,
    text=True,
    check=False,
).stdout.strip()

if branch == "main":
    print("Blocked: you are on main. Create a feature branch first.", file=sys.stderr)
    sys.exit(2)

sys.exit(0)
