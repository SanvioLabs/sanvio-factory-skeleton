"""The container (SPEC-005 REQ-001 to REQ-005): what can be checked without Docker.

CI builds the image and checks the firewall in a real container; these run everywhere.
"""
import importlib.util
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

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

        def run(cmd, cwd=None):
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


class Image(unittest.TestCase):
    def test_it_runs_as_a_user_who_may_sudo_only_the_firewall(self):
        text = (BOX / "Dockerfile").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^USER loop$")
        self.assertIn("NOPASSWD: /usr/local/bin/init-firewall.sh\"", text)
        self.assertNotIn("NOPASSWD: ALL", text)

    def test_no_sign_in_is_baked_in(self):
        text = (BOX / "Dockerfile").read_text(encoding="utf-8")
        self.assertFalse(re.search(r"(?mi)^(ENV|ARG)\s+\S*(TOKEN|KEY|SECRET|PASSWORD)", text))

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
        self.assertIn("https://api.github.com/zen", text)


if __name__ == "__main__":
    unittest.main()
