#!/usr/bin/env python3
"""The container's start (SPEC-005 REQ-003 to REQ-005): the egress allowlist, then the loop, then exit.

LOOP_MODE says what to run, from the workspace:

    run        python3 scripts/loop.py run, until stopped
    once       python3 scripts/loop.py run --once
    issue:N    python3 scripts/loop.py run --once --issue N
    shell      a shell, for the dev container; the firewall is still applied first

It exits with the loop's own code. Sign-ins come from the environment, never the image: GH_TOKEN for gh
and git, and ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN for Claude Code. For Azure DevOps, a service principal's
AZURE_CLIENT_ID and AZURE_TENANT_ID, with AZURE_CLIENT_SECRET or AZURE_CLIENT_CERTIFICATE_PATH, sign az in here.
If the firewall can't be applied, or az can't sign in, nothing else runs. Standard library only.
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


AZURE_HOSTS = ("https://dev.azure.com", "https://*.visualstudio.com")


def azure_sign_in(env, run):
    """Sign az in as the service principal env names. Why it couldn't, or None. az's own words aren't shown, since
    they can quote the tenant or the principal, and the secret then leaves the environment the loop gets."""
    secret, certificate = env.get("AZURE_CLIENT_SECRET"), env.get("AZURE_CLIENT_CERTIFICATE_PATH")
    if not env.get("AZURE_TENANT_ID") or not (secret or certificate):
        return "AZURE_CLIENT_ID needs AZURE_TENANT_ID, and AZURE_CLIENT_SECRET or AZURE_CLIENT_CERTIFICATE_PATH"
    command = ["az", "login", "--service-principal", "--username", env["AZURE_CLIENT_ID"],
               "--tenant", env["AZURE_TENANT_ID"], "--allow-no-subscriptions", "--output", "none"]
    command += ["--certificate", certificate] if certificate else ["--password", secret]
    try:
        code = run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
    except OSError:
        return "az isn't in this image; build it without --build-arg AZURE_CLI=no"
    env.pop("AZURE_CLIENT_SECRET", None)
    return "az couldn't sign in as the service principal in AZURE_CLIENT_ID (exit {})".format(code) if code else None


def become(command):
    """Hand this process over to the command, so docker stop's signal reaches the loop itself. From here on nothing it
    starts can become root, by sudo or any other way."""
    os.chdir(WORKSPACE)
    command = ["setpriv", "--no-new-privs"] + command
    os.execvp(command[0], command)


def main(env=os.environ, run=subprocess.run, last=None):
    """Prepare, then run the command LOOP_MODE stands for: last(command) if given, or run() and its exit code."""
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
    for key, value in (("user.name", "factory loop"), ("user.email", "loop@localhost")):
        if run(["git", "config", key], cwd=WORKSPACE, stdout=subprocess.DEVNULL).returncode != 0:
            run(["git", "config", "--global", key, value])  # git won't commit without one; the clone's own wins
    for host in AZURE_HOSTS:  # and to Azure Repos with a token az gives it, whoever az is signed in as
        run(["git", "config", "--global", "credential.{}.helper".format(host), "/usr/local/bin/git-credential-azure"])
    if env.get("AZURE_CLIENT_ID"):
        why = azure_sign_in(env, run)
        if why:
            print("start-loop: {}, so the loop won't start".format(why), file=sys.stderr)
            return 1
    if mode == "shell":
        print("start-loop: this is a shell in the container, and the loop isn't running. Work one issue with "
              "`python3 scripts/loop.py run --once`, or leave with `exit`.", file=sys.stderr)
    return last(command) if last else run(command, cwd=WORKSPACE).returncode


if __name__ == "__main__":
    sys.exit(main(last=become))
