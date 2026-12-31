import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import quiet_git  # noqa: E402,F401 (git does no upkeep behind a test that removes its repo)
import check_setup  # noqa: E402 (imported after the sys.path line above puts scripts/ on it)


class CheckSetupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / "AGENTS.md").write_text("# Rules\n")
        (self.root / "CLAUDE.md").write_text("@AGENTS.md\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, which=lambda tool: "/usr/bin/" + tool):
        out = io.StringIO()
        with redirect_stdout(out):
            code = check_setup.run(self.root, which, protection=lambda base: ("PASS", "protection: stand-in", None),
                                  repo=lambda: ("PASS", "repo: stand-in", None),
                                  sign_in=lambda: ("PASS", "sign-in: stand-in", None),
                                  origin=lambda: ("PASS", "origin: stand-in", None),
                                  labels=lambda: ("PASS", "labels: stand-in", None))
        return code, out.getvalue()

    def test_the_hook_is_off_by_default_and_an_unset_hooks_path_passes(self):
        """SPEC-005 REQ-007."""
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  hooks: the pre-commit hook is off", out)

    def test_pre_commit_true_without_the_hooks_path_fails_and_names_the_fix(self):
        (self.root / "loop.json").write_text(json.dumps({"pre_commit": True}))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("FAIL  hooks: pre_commit is true in loop.json, but core.hooksPath is not set", out)
        self.assertIn("git config core.hooksPath .githooks", out)

    def test_a_wired_clone_passes(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL", out)

    def test_a_claude_md_without_the_import_fails(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        (self.root / "CLAUDE.md").write_text("Rules are elsewhere.\n")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("FAIL  entry:", out)

    def test_missing_gh_fails(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        code, out = self.run_check(which=lambda tool: None if tool == "gh" else "/usr/bin/" + tool)
        self.assertEqual(code, 1)
        self.assertIn("FAIL  tools: gh not found", out)


    def test_an_empty_test_command_warns_that_rounds_pass_on_the_review_alone(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        (self.root / "loop.json").write_text(json.dumps({"test_command": ""}))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("WARN  tests: test_command is empty", out)

    def test_a_set_test_command_passes(self):
        self.assertEqual(check_setup.check_tests(self.root)[0], "PASS")

    def test_pre_commit_false_is_the_same_as_the_default(self):
        (self.root / "loop.json").write_text(json.dumps({"pre_commit": False}))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  hooks: the pre-commit hook is off", out)
        self.assertIn("CI still runs it", out)

    def test_a_hook_that_is_off_but_still_wired_passes(self):
        subprocess.run(["git", "-C", str(self.root), "config", "core.hooksPath", ".githooks"], check=True)
        (self.root / "loop.json").write_text(json.dumps({"pre_commit": False}))
        self.assertEqual(check_setup.check_hooks(self.root)[0], "PASS")

    def test_only_true_turns_the_hook_on(self):
        for value in ("true", 1, None, "on"):
            (self.root / "loop.json").write_text(json.dumps({"pre_commit": value}))
            self.assertEqual(check_setup.check_hooks(self.root)[0], "PASS", value)


    # -- the agents loop.json names

    def test_a_clone_with_no_name_or_email_for_commits_fails_until_it_has_them(self):
        nobody = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        kept = {k: v for k, v in os.environ.items() if k != "EMAIL" and not k.startswith(("GIT_AUTHOR", "GIT_COMMITTER"))}
        git = ["git", "-C", str(self.root), "config"]
        with mock.patch.dict(os.environ, dict(kept, **nobody), clear=True):
            # Not left to git's guess from the computer's name, which some computers have a good enough one for.
            subprocess.run(git + ["user.useConfigOnly", "true"], check=True)
            code, out = self.run_check()
            self.assertEqual(code, 1, out)
            self.assertIn("FAIL  author: git doesn't know whose name", out)
            self.assertIn("For this repo only: git config user.name", out)
            subprocess.run(git + ["user.name", "Sam"], check=True)
            subprocess.run(git + ["user.email", "sam@example.invalid"], check=True)
            self.assertEqual(check_setup.check_author(self.root)[0], "PASS")

    def test_an_agent_that_isnt_installed_fails_and_names_the_setting(self):
        code, out = self.run_check(which=lambda tool: None if tool == "claude" else "/usr/bin/" + tool)
        self.assertEqual(code, 1)
        self.assertIn("FAIL  agents: claude isn't installed here, and loop.json's agent and reader_agent start with it",
                      out)

    def test_each_agent_is_looked_for_by_the_command_it_starts_with(self):
        cfg = {"agent": "codex exec --sandbox workspace-write -", "reader_agent": '"/opt/my tools/claude" -p'}
        asked = []
        status, line, _ = check_setup.check_agents(self.root, lambda tool: asked.append(tool) or "/bin/x", cfg)
        self.assertEqual((status, sorted(asked)), ("PASS", ["/opt/my tools/claude", "codex"]))
        status, line, _ = check_setup.check_agents(self.root, lambda tool: None if tool == "codex" else "/bin/x", cfg)
        self.assertEqual(status, "FAIL")
        self.assertIn("codex isn't installed here, and loop.json's agent starts with it", line)

    def test_a_budget_warns_about_codex_in_either_role_without_printing_arguments(self):
        command = '"/some folder/CODEX.cmd" exec --token private-value -'
        for settings in (["agent"], ["reader_agent"], ["agent", "reader_agent"]):
            with self.subTest(settings=settings):
                cfg = dict.fromkeys(settings, command)
                cfg["max_issue_cost_usd"] = 5
                (self.root / "loop.json").write_text(json.dumps(cfg))
                code, out = self.run_check()
                self.assertEqual(code, 0, out)
                self.assertEqual(out.count("WARN"), 1, out)  # one warning about cost, not two
                self.assertIn("on Codex, loop.json's " + " and ".join(settings) + ": it", out)
                self.assertIn("max_issue_cost_usd", out)
                self.assertNotIn("private-value", out)

    def test_the_budget_warning_needs_both_a_limit_and_a_codex_command(self):
        for cfg in ({"agent": "codex exec -"}, {"reader_agent": "codex", "max_issue_cost_usd": 0},
                    {"agent": "claude -p codex", "max_issue_cost_usd": 5}):
            self.assertIsNone(check_setup.check_cost(cfg), cfg)
        cfg = {"agent": "codex exec -", "max_issue_cost_usd": 5}
        self.assertEqual(check_setup.check_cost(cfg)[0], "WARN")
        self.assertEqual(check_setup.check_agents(self.root, lambda tool: None, cfg)[0], "FAIL")

    def test_an_agent_by_a_path_in_the_clone_is_found_and_an_empty_one_fails(self):
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "mine").write_text("")
        cfg = {"agent": "scripts/mine", "reader_agent": "scripts/mine"}
        self.assertEqual(check_setup.check_agents(self.root, lambda tool: None, cfg)[0], "PASS")
        self.assertEqual(check_setup.check_agents(self.root, lambda tool: "/bin/x", {"agent": " "})[0], "FAIL")
        self.assertEqual(check_setup.check_agents(self.root, lambda tool: "/bin/x", {"agent": 'claude "'})[0], "FAIL")

    def test_a_budget_that_cant_see_codex_spend_is_a_warning(self):
        codex = {"max_issue_cost_usd": 5, "agent": "codex exec -", "reader_agent": "claude -p"}
        status, line, fix = check_setup.check_cost(codex)
        self.assertEqual(status, "WARN")
        self.assertIn("nothing enforces max_issue_cost_usd, $5.00, on Codex, loop.json's agent:", line)
        self.assertIn("./factory add usage", fix)
        for cfg in ({}, {"max_issue_cost_usd": 5}, dict(codex, cost="usage"), dict(codex, max_issue_cost_usd=0),
                    {"max_issue_cost_usd": 5, "agent": " "}):
            self.assertIsNone(check_setup.check_cost(cfg), cfg)

    def test_on_windows_a_cmd_file_has_to_be_named_with_its_extension(self):
        """subprocess finds a bare name there only when it's an .exe, though the PATH search finds claude.cmd too."""
        with mock.patch.object(check_setup.loop, "on_windows", lambda: True):
            found = check_setup.check_agents(self.root, lambda tool: "C:\\npm\\claude.CMD", {})
            self.assertEqual(found[0], "FAIL")
            self.assertIn("claude.cmd", found[2])
            cfg = {"agent": "claude.cmd -p", "reader_agent": "claude.cmd -p"}
            self.assertEqual(check_setup.check_agents(self.root, lambda tool: "C:\\npm\\claude.cmd", cfg)[0], "PASS")


HOOK = Path(__file__).resolve().parent.parent / ".githooks" / "pre-commit"


@unittest.skipIf(shutil.which("sh") is None, "no sh to run the hook with")
class PreCommitHookTest(unittest.TestCase):
    """The hook checks what's staged, or with PRE_COMMIT_ALL=1, as CI runs it, every tracked file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / "notes.txt").write_text("nothing secret\n")
        self.git("add", "notes.txt")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def hook(self, every=False):
        env = dict(os.environ, PRE_COMMIT_ALL="1" if every else "")
        done = subprocess.run([shutil.which("sh"), str(HOOK)], cwd=str(self.root), env=env, capture_output=True,
                              text=True)
        return done.returncode, done.stdout

    def test_a_clean_tree_passes_both_ways(self):
        self.assertEqual(self.hook()[0], 0)
        self.assertEqual(self.hook(every=True)[0], 0)

    def test_every_file_mode_catches_a_key_committed_without_the_hook(self):
        (self.root / "deploy.pem").write_text("not really a key\n")
        self.git("add", "deploy.pem")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "no hook ran")
        self.assertEqual(self.hook()[0], 0)  # nothing staged now
        code, out = self.hook(every=True)
        self.assertEqual(code, 1)
        self.assertIn("deploy.pem looks like a credential file", out)

class ExtensionsTest(unittest.TestCase):
    """REQ-016: every file factory.json lists is there; a changed one is a note, a missing one a FAIL."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "notes.py").write_bytes(b"notes\n")
        entry = {"source": {"repo": "https://github.com/example/tools", "path": "x", "ref": "main",
                            "commit": "a" * 40},
                 "files": {"scripts/notes.py": check_setup.extensions.digest(b"notes\n")},
                 "rows": {}, "requires": [], "packs": []}
        (self.root / "factory.json").write_text(json.dumps({"extensions": {"notes": entry}}), encoding="utf-8")

    def test_no_manifest_or_every_file_there_passes(self):
        self.assertEqual(check_setup.check_extensions(self.root)[0], "PASS")
        (self.root / "factory.json").unlink()
        self.assertEqual(check_setup.check_extensions(self.root)[0], "PASS")

    def test_a_file_changed_here_is_a_note(self):
        (self.root / "scripts" / "notes.py").write_bytes(b"mine\n")
        status, line, fix = check_setup.check_extensions(self.root)
        self.assertEqual(status, "WARN")
        self.assertIn("scripts/notes.py", line)

    def test_a_missing_file_or_a_manifest_that_isnt_sound_fails(self):
        (self.root / "scripts" / "notes.py").unlink()
        status, line, fix = check_setup.check_extensions(self.root)
        self.assertEqual(status, "FAIL")
        self.assertIn("scripts/notes.py", line)
        (self.root / "factory.json").write_text('{"extensions": {"notes": {"source": {"commit": "main"}}}}',
                                                encoding="utf-8")
        self.assertEqual(check_setup.check_extensions(self.root)[0], "FAIL")


class RepoTest(unittest.TestCase):
    """check_repo(): gh has to work on origin's repo, which a fork made with `gh repo fork` doesn't by default."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "remote", "add", "origin",
                        "https://github.com/you/my-factory.git"], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def gh(self, name, issues=True, code=0):
        return lambda cmd: (code, json.dumps({"nameWithOwner": name, "hasIssuesEnabled": issues}))

    def test_gh_on_origins_repo_with_issues_on_passes(self):
        status, line, _ = check_setup.check_repo(self.root, self.gh("you/my-factory"))
        self.assertEqual((status, line), ("PASS", "repo: gh works on you/my-factory, with issues on"))

    def test_gh_pointed_at_the_skeleton_fails_and_names_set_default(self):
        status, line, fix = check_setup.check_repo(self.root, self.gh("SanvioLabs/sanvio-factory-skeleton"))
        self.assertEqual(status, "FAIL")
        self.assertIn("SanvioLabs/sanvio-factory-skeleton", line)
        self.assertEqual(fix, "gh repo set-default you/my-factory")

    def test_issues_off_fails_and_names_the_switch(self):
        status, _, fix = check_setup.check_repo(self.root, self.gh("you/my-factory", issues=False))
        self.assertEqual((status, fix), ("FAIL", "gh repo edit you/my-factory --enable-issues"))

    def test_a_github_host_with_an_external_tracker_doesnt_require_issues(self):
        cfg = {"code_host": "github", "tracker": "azure-devops"}
        for enabled in (False, True):
            run = self.gh("you/my-factory", issues=enabled)
            status, line, fix = check_setup.check_repo(self.root, run, cfg)
            self.assertEqual((status, fix), ("PASS", None))
            self.assertIn("azure-devops", line)
            self.assertNotIn("with issues on", line)
            wrong = self.gh("other/repo", issues=enabled)
            status, _, fix = check_setup.check_repo(self.root, wrong, cfg)
            self.assertEqual((status, fix), ("FAIL", "gh repo set-default you/my-factory"))
        disabled = self.gh("you/my-factory", issues=False)
        self.assertEqual(check_setup.check_repo(self.root, disabled, {"tracker": "github"})[0], "FAIL")

    def test_the_name_is_compared_without_case_and_an_ssh_origin_counts(self):
        subprocess.run(["git", "-C", str(self.root), "remote", "set-url", "origin",
                        "git@github.com:You/My-Factory.git"], check=True)
        self.assertEqual(check_setup.check_repo(self.root, self.gh("you/my-factory"))[0], "PASS")

    def test_gh_that_cant_answer_warns_and_never_passes(self):
        self.assertEqual(check_setup.check_repo(self.root, lambda cmd: (1, "{}"))[0], "WARN")
        self.assertEqual(check_setup.check_repo(self.root, lambda cmd: (0, "not json"))[0], "WARN")

    def test_an_origin_off_github_warns(self):
        subprocess.run(["git", "-C", str(self.root), "remote", "set-url", "origin",
                        "https://dev.azure.com/org/project/_git/repo"], check=True)
        self.assertEqual(check_setup.check_repo(self.root, self.gh("you/my-factory"))[0], "WARN")

    def test_origin_still_sanvios_public_repo_fails_unless_you_can_push_to_it(self):
        public = "SanvioLabs/sanvio-factory-skeleton"
        subprocess.run(["git", "-C", str(self.root), "remote", "set-url", "origin",
                        "https://github.com/{}.git".format(public)], check=True)

        def answers(permission, code=0):
            return lambda cmd: (code, json.dumps({"nameWithOwner": public, "hasIssuesEnabled": True,
                                                  "viewerPermission": permission}))
        for run in (answers("READ"), answers(""), answers(None, code=1)):
            status, line, fix = check_setup.check_repo(self.root, run)
            self.assertEqual(status, "FAIL")
            self.assertIn("origin is still {}, Sanvio Labs' public repo".format(public), line)
            self.assertIn("git remote set-url origin", fix)
        self.assertEqual(check_setup.check_repo(self.root, answers("WRITE"))[0], "WARN")

    def test_another_code_host_skips_the_check(self):
        self.assertIsNone(check_setup.check_repo(self.root, self.gh("x/y"), cfg={"code_host": "azure-devops"}))


class OriginTest(unittest.TestCase):
    """check_origin() asks origin itself, with git alone, so it works for any code host."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root, self.origin = Path(self.tmp.name) / "work", Path(self.tmp.name) / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.root)], check=True)

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
                       + list(args), check=True, capture_output=True)

    def test_no_origin_fails(self):
        self.assertEqual(check_setup.check_origin(self.root, "main")[0], "FAIL")

    def test_an_origin_nobody_answers_at_fails_and_never_shows_the_url(self):
        self.git("remote", "add", "origin", (self.origin.parent / "gone.git").as_uri() + "?token=s3cret")
        status, line, fix = check_setup.check_origin(self.root, "main")
        self.assertEqual(status, "FAIL")
        self.assertIn("couldn't reach origin", line)
        self.assertNotIn("s3cret", line + fix)

    def test_an_origin_without_the_base_branch_fails_and_says_to_push_it(self):
        self.git("remote", "add", "origin", str(self.origin))
        status, line, fix = check_setup.check_origin(self.root, "main")
        self.assertEqual((status, fix), ("FAIL", "git push -u origin main"))
        self.assertIn("has no main branch", line)

    def test_an_origin_with_the_base_branch_passes(self):
        self.git("remote", "add", "origin", str(self.origin))
        self.git("commit", "--allow-empty", "-qm", "one")
        self.git("push", "-q", "origin", "main")
        self.assertEqual(check_setup.check_origin(self.root, "main")[0], "PASS")
        self.assertEqual(check_setup.check_origin(self.root, "staging")[0], "FAIL")

    def test_git_never_stops_to_ask_for_a_password_and_has_a_time_limit(self):
        self.git("remote", "add", "origin", str(self.origin))
        with mock.patch.object(check_setup.subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 1)) as run, \
                mock.patch.object(check_setup, "git", return_value="set"):
            self.assertEqual(check_setup.check_origin(self.root, "main")[0], "FAIL")
        self.assertEqual(run.call_args[1]["env"]["GIT_TERMINAL_PROMPT"], "0")
        self.assertLessEqual(run.call_args[1]["timeout"], 30)


class GitHubSignInAndLabelsTest(unittest.TestCase):
    """The sign-in and the labels, asked through the adapters, so another tracker is never asked about GitHub."""

    def test_signed_out_fails_by_the_exit_code_and_never_shows_what_gh_said(self):
        for code in (4, 1):
            status, line, fix = check_setup.check_sign_in({}, lambda cmd: (code, "gho_not_a_real_token"))
            self.assertEqual(status, "FAIL")
            self.assertIn("gh auth login", fix)
            self.assertNotIn("gho_", line + fix)
        self.assertIn("gh is signed out", check_setup.check_sign_in({}, lambda cmd: (4, ""))[1])
        self.assertIn("couldn't use gh's sign-in", check_setup.check_sign_in({}, lambda cmd: (1, ""))[1])

    def test_signed_in_passes_and_asks_once_for_a_tracker_and_code_host_that_are_the_same(self):
        calls = []
        self.assertEqual(check_setup.check_sign_in({}, lambda cmd: calls.append(cmd) or (0, ""))[0], "PASS")
        self.assertEqual(calls, [["gh", "api", "rate_limit", "--silent"]])

    def labels(self, names, cfg=None, code=0):
        return check_setup.check_labels(cfg or {}, lambda cmd: (code, json.dumps([{"name": n} for n in names])))

    def test_both_labels_there_pass_whatever_their_case(self):
        self.assertEqual(self.labels(["bug", "Loop-Ready", "loop-blocked"])[0], "PASS")

    def test_no_ready_label_fails_and_no_blocked_label_warns_each_with_the_command(self):
        status, line, fix = self.labels(["bug"])
        self.assertEqual((status, fix), ("FAIL", "gh label create loop-ready && gh label create loop-blocked"))
        self.assertIn("loop-ready and loop-blocked", line)
        self.assertEqual(self.labels(["loop-ready"])[::2], ("WARN", "gh label create loop-blocked"))

    def test_the_names_are_loop_jsons_own(self):
        cfg = {"ready_label": "go", "blocked_label": "stuck here"}
        self.assertEqual(self.labels(["go", "stuck here"], cfg)[0], "PASS")
        self.assertEqual(self.labels(["go"], cfg)[2], 'gh label create "stuck here"')

    def test_a_missing_next_label_still_passes_and_says_what_its_for(self):
        status, line, fix = self.labels(["loop-ready", "loop-blocked"])
        self.assertEqual((status, fix), ("PASS", None))
        self.assertIn("loop-next", line)
        self.assertNotIn("loop-next", self.labels(["loop-ready", "loop-blocked", "Loop-Next"])[1])

    def test_labels_that_cant_be_read_warn(self):
        self.assertEqual(self.labels([], code=1)[0], "WARN")


class ProtectionTest(unittest.TestCase):
    """check_protection() asks gh what the base branch requires, through a stand-in runner."""

    def runner(self, code, out):
        return mock.Mock(return_value=(code, out))

    def test_branch_protection(self):
        reviews = {"required_pull_request_reviews": {"required_approving_review_count": 0}}
        checks = {"contexts": ["tests (3.9)"], "checks": [{"context": "tests (3.9)", "app_id": 15368}]}
        cases = [
            (0, dict(reviews, required_status_checks=checks), "PASS", "main requires a pull request and 1 check", None),
            (0, dict(reviews, required_status_checks=None), "FAIL", "no required check", "Require status checks"),
            (0, {"required_status_checks": {"contexts": [], "checks": [{"context": "tests"}]}},
             "FAIL", "doesn't require a pull request", None),
            (1, {"message": "Branch not protected", "status": "404"}, "FAIL", "main isn't protected", None),
            (1, {"message": "Not Found", "status": "404"}, "WARN", "couldn't read", None),
            (0, "not json", "WARN", None, None),
        ]
        for code, data, expected, why, action in cases:
            with self.subTest(response=data):
                body = data if isinstance(data, str) else json.dumps(data)
                status, line, fix = check_setup.check_protection("main", self.runner(code, body))
                self.assertEqual(status, expected)
                if why:
                    self.assertIn(why, line)
                if action:
                    self.assertIn(action, fix)

    def test_a_plan_that_doesnt_offer_protection_is_told_apart_from_no_access(self):
        """GitHub's own words, read 2026-12-25 from a private repo on a free account."""
        out = json.dumps({"message": "Upgrade to GitHub Pro or make this repository public to enable this feature.",
                          "status": "403"})
        status, line, fix = check_setup.check_protection("main", self.runner(1, out))
        self.assertEqual(status, "WARN")
        self.assertIn("GitHub plan doesn't offer it for a private repo", line)
        self.assertIn("read the checks", fix)
        self.assertNotIn("Settings > Branches", fix)
        status, line, _ = check_setup.check_protection("main", self.runner(1, json.dumps({"message": "Not Found"})))
        self.assertNotIn("plan", line)
        status, line, _ = check_setup.check_protection("gone", self.runner(1, json.dumps({"message": "Branch not found"})))
        self.assertIn("there's no gone branch on GitHub", line)

    def test_it_asks_about_the_base_branch_of_this_repo(self):
        run = self.runner(1, "")
        check_setup.check_protection("staging", run)
        first = run.call_args_list[0].args[0]
        self.assertEqual(first[:2], ["gh", "api"])
        self.assertIn("branches/staging/protection", first[2])
        self.assertIn("{owner}/{repo}", first[2])

class AdapterTest(unittest.TestCase):
    """SPEC-008 REQ-008: the tools, the settings and the base's protection come from loop.json's adapters."""

    BOARD = """
from adapters import AdapterError
from adapters.repo import Tracker, CodeHost

class Tracker(Tracker):
    TOOLS = ("az",)
    SIGN_IN = "az login"
    def me(self): return "pat"
    def ready(self): return []
    def blocked(self): return []
    def children(self, number): return []
    def state(self, number): return "open"
    def mark(self, number, add=(), remove=()): pass
    def comment(self, number, text): pass
    def fields(self, number): return {}

class CodeHost(CodeHost):
    TOOLS = ("az",)
    SIGN_IN = "az login"
    def open_pr(self, branch): return None
    def create_pr(self, base, branch, title, body, item): return ""
    def pr_state(self, link): return ("open", "", None)
    def protection(self, base):
        if base == "locked":
            raise AdapterError("read {}'s policies".format(base), "board", "HTTP 401: sign in with az login")
        return (True, 2)
"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder / "repo").mkdir()
        (self.folder / "repo" / "board.py").write_text(self.BOARD, encoding="utf-8")
        self.cfg = {"tracker": "board", "code_host": "board"}

    def folder_patch(self):
        return mock.patch.object(check_setup.adapters, "FOLDER", self.folder)

    def test_the_default_adapters_pass_and_need_gh(self):
        self.assertEqual(check_setup.check_adapters({})[:2], ("PASS", "adapters: tracker github, code_host github"))
        self.assertEqual(check_setup.adapter_tools({}), (["gh"], "gh auth login"))

    def test_an_adapter_that_cant_be_used_fails_naming_the_setting(self):
        status, line, fix = check_setup.check_adapters({"tracker": "jira"})
        self.assertEqual(status, "FAIL")
        self.assertIn("tracker in loop.json is 'jira'", line)
        self.assertIn("loop.json", fix)

    def test_the_tools_and_sign_in_are_the_adapters_own(self):
        with self.folder_patch():
            self.assertEqual(check_setup.adapter_tools(self.cfg), (["az"], "az login"))
            status, line, fix = check_setup.check_tools(lambda tool: None if tool == "az" else "/usr/bin/" + tool,
                                                        *check_setup.adapter_tools(self.cfg))
        self.assertEqual((status, line), ("FAIL", "tools: az not found"))
        self.assertIn("az login", fix)

    def test_an_adapter_that_cant_say_is_asked_nothing_on_github(self):
        calls = []

        def run(cmd):
            calls.append(cmd)
            return 0, "[]"
        with self.folder_patch():
            self.assertIsNone(check_setup.check_sign_in(self.cfg, run))
            self.assertIsNone(check_setup.check_labels(self.cfg, run))
        self.assertEqual(calls, [])

    def test_an_adapter_that_cant_be_loaded_is_left_to_the_adapters_line(self):
        self.assertIsNone(check_setup.check_sign_in({"tracker": "jira"}, lambda cmd: (0, "")))
        self.assertIsNone(check_setup.check_labels({"tracker": "jira"}, lambda cmd: (0, "")))

    def test_protection_is_read_through_the_code_host(self):
        with self.folder_patch():
            status, line, _ = check_setup.check_protection("main", cfg=self.cfg)
            self.assertEqual((status, line), ("PASS", "protection: main requires a pull request and 2 checks"))
            status, line, _ = check_setup.check_protection("locked", cfg=self.cfg)
        self.assertEqual(status, "WARN")
        self.assertIn("couldn't read locked's protection: HTTP 401: sign in with az login", line)


class Stdin(unittest.TestCase):
    def test_nothing_it_starts_is_given_what_was_piped_to_it(self):
        """A tracker's API token can be on stdin until the tracker takes it."""
        done = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch.object(check_setup.subprocess, "run", return_value=done) as run:
            check_setup.git(".", "remote")
            check_setup.gh_api(["gh", "api", "user"])
            check_setup.check_origin(".", "main")
        self.assertGreaterEqual(run.call_count, 3)
        for call in run.call_args_list:
            self.assertEqual(call.kwargs.get("stdin"), subprocess.DEVNULL, call.args)


if __name__ == "__main__":
    unittest.main()
