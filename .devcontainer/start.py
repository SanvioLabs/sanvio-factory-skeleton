#!/usr/bin/env python3
"""The container's start (SPEC-005 REQ-003 to REQ-005): the egress allowlist, then the loop, then exit.

LOOP_MODE says what to run, from the workspace:

    run        python3 scripts/loop.py run, until stopped
    once       python3 scripts/loop.py run --once
    issue:N    python3 scripts/loop.py run --once --issue N
    shell      a shell, for the dev container; the firewall is still applied first

It exits with the loop's own code. Sign-ins come from the environment, never the image: GH_TOKEN for gh
and git, and ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN for Claude Code. If the firewall can't be
applied, nothing else runs. Standard library only.
From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import os
import re
import subprocess
import sys

WORKSPACE = os.environ.get("LOOP_WORKSPACE", "/workspace")


def command_for(mode):
    """The command LOOP_MODE stands for, or None for one it doesn't know."""
    loop = [sys.executable, "scripts/loop.py", "run"]
    if mode == "run":
        return loop
    if mode == "once":
        return loop + ["--once"]
    found = re.fullmatch(r"issue:(\d+)", mode or "")
    if found:
        return loop + ["--once", "--issue", found.group(1)]
    if mode == "shell":
        return ["/bin/bash"]
    return None


def main(env=os.environ, run=subprocess.run):
    mode = env.get("LOOP_MODE", "shell")
    command = command_for(mode)
    if command is None:
        print("start-loop: LOOP_MODE is {!r}; use run, once, issue:N or shell".format(mode), file=sys.stderr)
        return 2
    if run(["sudo", "/usr/local/bin/init-firewall.sh", WORKSPACE]).returncode != 0:
        print("start-loop: the egress allowlist couldn't be applied (the line above says why), so the loop "
              "won't start. The container needs --cap-add=NET_ADMIN --cap-add=NET_RAW.", file=sys.stderr)
        return 1
    # A workspace shared from Windows shows as owned by root, and git refuses a repo someone else owns.
    run(["git", "config", "--global", "--add", "safe.directory", WORKSPACE])
    if env.get("GH_TOKEN"):
        run(["gh", "auth", "setup-git"])  # git pushes with the same token gh uses
    return run(command, cwd=WORKSPACE).returncode


if __name__ == "__main__":
    sys.exit(main())
