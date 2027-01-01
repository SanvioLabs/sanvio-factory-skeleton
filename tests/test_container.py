"""The container (SPEC-005 REQ-001 to REQ-005): what can be checked without Docker.

CI builds the image and checks the firewall in a real container; these run everywhere.
"""
import contextlib
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
BOX = ROOT / ".devcontainer"
spec = importlib.util.spec_from_file_location("start", BOX / "start.py")
start = importlib.util.module_from_spec(spec)
spec.loader.exec_module(start)


class Modes(unittest.TestCase):
    def test_each_mode_runs_the_loop_its_way(self):
        self.assertEqual(start.command_for("run")[1:], ["scripts/loop.py", "run"])
        self.assertEqual(start.command_for("once")[1:], ["scripts/loop.py", "run", "--once"])
        self.assertEqual(start.command_for("issue:12")[1:], ["scripts/loop.py", "run", "--once", "--issue", "12"])
        self.assertEqual(start.command_for("shell"), ["/bin/bash"])

    def test_an_unknown_mode_is_refused(self):
        for mode in ("", "issue:", "issue:x", "issue:12;rm", "RUN", None):
            self.assertIsNone(start.command_for(mode), mode)

    def run_main(self, env, firewall=0):
        calls = []

        def run(cmd, cwd=None, **quiet):
            calls.append(cmd)
            return SimpleNamespace(returncode=firewall if "init-firewall.sh" in " ".join(cmd) else 7)
        return start.main(env=env, run=run), calls

    def test_the_firewall_goes_first_and_the_loop_code_comes_back(self):
        code, calls = self.run_main({"LOOP_MODE": "once", "GH_TOKEN": "x"})
        self.assertEqual(code, 7)
        self.assertIn("init-firewall.sh", " ".join(calls[0]))
        self.assertEqual(calls[-1][1:], ["scripts/loop.py", "run", "--once"])
        self.assertIn(["gh", "auth", "setup-git"], calls)

    def test_nothing_runs_when_the_firewall_fails(self):
        code, calls = self.run_main({"LOOP_MODE": "run"}, firewall=1)
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 1)

    def test_an_unknown_mode_runs_nothing(self):
        code, calls = self.run_main({"LOOP_MODE": "deploy"})
        self.assertEqual((code, calls), (2, []))

    def test_a_shell_says_the_loop_isnt_running_and_how_to_start_it(self):
        for mode, said in (("shell", True), ("once", False)):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.run_main({"LOOP_MODE": mode})
            self.assertEqual("the loop isn't running" in err.getvalue(), said, mode)
            self.assertEqual("scripts/loop.py run --once" in err.getvalue(), said, mode)

    def test_the_loop_can_commit_with_no_git_identity_of_its_own(self):
        """A fresh container has none, and git refuses to commit without one. The clone's own is kept."""
        _, calls = self.run_main({"LOOP_MODE": "once"})  # the stand-in answers 7 to git config: none set
        self.assertIn(["git", "config", "--global", "user.name", "factory loop"], calls)
        self.assertIn(["git", "config", "--global", "user.email", "loop@localhost"], calls)
        _, calls, _, _ = self.azure(0)  # and 0 here: one is set already
        self.assertFalse(any("user.email" in c and "--global" in c for c in calls))

    AZURE = {"LOOP_MODE": "once", "AZURE_CLIENT_ID": "app", "AZURE_TENANT_ID": "tenant", "AZURE_CLIENT_SECRET": "s3cret"}

    def azure(self, az, **more):
        """main() with az answering that exit code, or raising it: (exit code, calls, the environment after)."""
        env, calls = dict(self.AZURE, **more), []

        def run(cmd, cwd=None, **quiet):
            calls.append(cmd)
            if cmd[0] == "az" and isinstance(az, Exception):
                raise az
            return SimpleNamespace(returncode=az if cmd[0] == "az" else 0)
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            code = start.main(env=env, run=run)
        self.assertNotIn("s3cret", said.getvalue())
        return code, calls, env, said.getvalue()

    def test_a_service_principal_signs_az_in_after_the_firewall_and_before_the_loop(self):
        code, calls, env, _ = self.azure(0)
        names = [c[0] if c[0] != "sudo" else "firewall" for c in calls]
        self.assertEqual(code, 0)
        self.assertLess(names.index("firewall"), names.index("az"))
        self.assertEqual(calls[-1][1:], ["scripts/loop.py", "run", "--once"])
        self.assertNotIn("AZURE_CLIENT_SECRET", env)  # the loop and its agents don't get it

    def test_a_certificate_is_used_over_a_secret(self):
        _, calls, _, _ = self.azure(0, AZURE_CLIENT_CERTIFICATE_PATH="/c.pem")
        login = next(c for c in calls if c[0] == "az")
        self.assertIn("--certificate", login)
        self.assertNotIn("--password", login)

    def test_no_loop_when_az_cant_sign_in(self):
        for az, words in ((1, "exit 1"), (FileNotFoundError(), "AZURE_CLI=no")):
            code, calls, _, said = self.azure(az)
            self.assertEqual(code, 1)
            self.assertIn(words, said)
            self.assertNotIn("scripts/loop.py", " ".join(calls[-1]))
        code, calls, _, said = self.azure(0, AZURE_TENANT_ID="")
        self.assertEqual((code, "AZURE_TENANT_ID" in said, any(c[0] == "az" for c in calls)), (1, True, False))

    def test_without_a_service_principal_az_isnt_run(self):
        _, calls = self.run_main({"LOOP_MODE": "once"})
        self.assertFalse(any(c[0] == "az" for c in calls))


class AzureReposCredential(unittest.TestCase):
    def ask(self, text, action="get", az="#!/bin/sh\necho tok\n"):
        with tempfile.TemporaryDirectory() as tmp:
            stand_in = Path(tmp) / "az"
            stand_in.write_text(az)
            stand_in.chmod(0o755)
            return subprocess.run([sys.executable, str(BOX / "git-credential-azure"), action], input=text, text=True,
                                  capture_output=True, env=dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"])).stdout

    @unittest.skipIf(os.name == "nt", "the stand-in az is a shell script; the helper runs only in the container")
    def test_it_answers_azure_repos_over_https_and_nothing_else(self):
        for host in ("dev.azure.com", "fabrikam.visualstudio.com"):
            self.assertIn("password=tok\n", self.ask("protocol=https\nhost={}\n\n".format(host)))
        for text in ("protocol=https\nhost=github.com\n\n", "protocol=http\nhost=dev.azure.com\n\n",
                     "protocol=https\nhost=dev.azure.com.example.net\n\n"):
            self.assertEqual(self.ask(text), "")
        self.assertEqual(self.ask("protocol=https\nhost=dev.azure.com\n\n", action="store"), "")
        self.assertEqual(self.ask("protocol=https\nhost=dev.azure.com\n\n", az="#!/bin/sh\nexit 1\n"), "")


class Image(unittest.TestCase):
    def test_it_runs_as_a_user_who_may_sudo_only_the_firewall(self):
        text = (BOX / "Dockerfile").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^USER loop$")
        self.assertIn("NOPASSWD: /usr/local/bin/init-firewall.sh\"", text)
        self.assertNotIn("NOPASSWD: ALL", text)

    def test_the_firewall_is_set_once_and_takes_nothing_from_the_folder_it_is_run_in(self):
        """It runs as root. CI tries both in a real container; this holds the lines that settle it."""
        text = (BOX / "init-firewall.sh").read_text(encoding="utf-8")
        first = text.index("python3 ")
        for line in ("\ncd /  #", "if ! RULES=$(iptables -S OUTPUT); then", 'if [[ "$RULES" == *"-j REJECT"* ]]; then'):
            self.assertLess(text.index(line), first, line)
        self.assertLess(first, text.index("iptables -F OUTPUT"))
        self.assertEqual(re.findall(r"python3 (?!-I )\S*", text), [])

    @unittest.skipIf(os.name == "nt", "the start script runs only in the container")
    def test_nothing_the_loop_starts_can_become_root(self):
        with mock.patch.object(start.os, "chdir"), mock.patch.object(start.os, "execvp") as became:
            start.become(["/bin/bash"])
        became.assert_called_once_with("setpriv", ["setpriv", "--no-new-privs", "/bin/bash"])

    def test_an_init_clears_away_ended_processes(self):
        """Without one they count as still running, so the loop waits for agents that have already ended."""
        self.assertIn('ENTRYPOINT ["/usr/bin/tini", "--", ', (BOX / "Dockerfile").read_text(encoding="utf-8"))
        self.assertIn('"init": true', (BOX / "devcontainer.json").read_text(encoding="utf-8"))

    def test_no_sign_in_is_baked_in(self):
        text = (BOX / "Dockerfile").read_text(encoding="utf-8")
        self.assertFalse(re.search(r"(?mi)^(ENV|ARG)\s+\S*(TOKEN|KEY|SECRET|PASSWORD)", text))

    def test_the_sandbox_setup_takes_the_same_signing_key_and_holds_no_sign_in(self):
        text = (BOX / "sandbox-setup.sh").read_text(encoding="utf-8")
        key = re.compile(r"\b[0-9A-F]{40}\b")
        self.assertEqual(key.findall(text), key.findall((BOX / "Dockerfile").read_text(encoding="utf-8")))
        self.assertFalse(re.search(r"(?i)az login .*(-p|--password)\b|client_secret|_token=", text))

    def test_the_container_gets_the_capabilities_the_firewall_needs(self):
        text = (BOX / "devcontainer.json").read_text(encoding="utf-8")
        self.assertIn("--cap-add=NET_ADMIN", text)
        self.assertIn("init-firewall.sh", text)

    def test_every_text_file_keeps_lf_in_a_windows_checkout(self):
        """With CRLF on disk, git inside the Linux container calls every file modified."""
        text = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^\* text=auto eol=lf$")

    def test_the_firewall_checks_itself_and_rejects_the_rest(self):
        text = (BOX / "init-firewall.sh").read_text(encoding="utf-8")
        self.assertIn("iptables -A OUTPUT -j REJECT", text)
        self.assertIn("https://example.com", text)
        self.assertIn("egress_allow", text)

    def test_githubs_address_list_is_asked_for_again_when_a_request_is_refused(self):
        """GitHub limits unsigned requests per address, and a shared CI runner's address runs out (2026-12-21)."""
        text = (BOX / "init-firewall.sh").read_text(encoding="utf-8")
        fetch = next(line for line in text.splitlines() if "https://api.github.com/meta" in line)
        self.assertIn("--retry-all-errors", fetch)
        self.assertRegex(fetch, r"--retry [1-9]")

    def test_when_githubs_list_cant_be_read_its_hosts_are_allowed_by_name(self):
        """Five refusals in a row on a CI runner (2026-12-21): the firewall still goes up, from DNS, and still
        checks itself. Only the list's ranges are lost, never the check."""
        text = (BOX / "init-firewall.sh").read_text(encoding="utf-8")
        self.assertRegex(text, r"if ! ranges=\$\(")
        for host in ("github.com", "api.github.com", "codeload.github.com", "objects.githubusercontent.com"):
            self.assertRegex(text, r"GITHUB_HOSTS=\"[^\"]*\b{}\b".format(host.replace(".", r"\.")))
        for probe in ("https://api.github.com/zen", "https://example.com"):  # any answer counts, a 403 too
            self.assertRegex(text, r"curl -sS? --max-time \d+ -o /dev/null " + re.escape(probe))

    def test_a_host_allowed_by_name_keeps_the_address_that_was_allowed(self):
        """GitHub's list was refused and the next look-up gave another address, so the loop didn't start on a CI
        runner (2026-12-26). CI runs the whole script with both; this holds the lines that settle it."""
        text = (BOX / "init-firewall.sh").read_text(encoding="utf-8")
        self.assertIn('PINS+="$ip $host # init-firewall"', text)
        self.assertRegex(text, r'printf [^\n]*"\$PINS" > /etc/hosts')
        self.assertLess(text.index("> /etc/hosts"), text.index("https://api.github.com/zen"))


if __name__ == "__main__":
    unittest.main()
