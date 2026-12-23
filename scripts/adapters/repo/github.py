"""GitHub as the loop's tracker and code host, through the gh CLI (SPEC-008 REQ-003). The default for both.

Each call is the one the loop made itself before adapters, so a factory on GitHub works as it did. gh picks the
repository from the checkout's remotes, an `upstream` one first unless `gh repo set-default` names one, so
check_setup.py fails unless it's origin's. Its sign-in is gh's own.
From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import json

from adapters import AdapterError, repo

GH = ["gh"]
LIMIT = 1000  # the most issues one list asks for: a low cap would hide the oldest ready issue


class GitHubSide:
    NAME = "github"
    TOOLS = ("gh",)
    SIGN_IN = "gh auth login"

    def gh(self, action, *args):
        """gh's output for args, or AdapterError naming action. gh writes an API error's JSON to stdout, so the
        exit code decides."""
        code, out = self.run(GH + list(args))
        if code != 0:
            raise AdapterError(action, self.NAME, (out or "").strip()[:200] or "exit {}".format(code))
        return out or ""

    def json(self, action, *args):
        try:
            return json.loads(self.gh(action, *args) or "null")
        except ValueError:
            raise AdapterError(action, self.NAME, "gh's answer wasn't JSON")


def as_item(issue, state="open"):
    return repo.item(issue["number"], issue.get("title"), issue.get("body"),
                         [label["name"] for label in issue.get("labels") or []],
                         [person["login"] for person in issue.get("assignees") or []], issue.get("state") or state)


class Tracker(GitHubSide, repo.Tracker):
    """GitHub Issues: labels are the markers, sub-issues an epic's children."""

    has_fields = False  # GitHub issues have no custom fields, so loop.json's "fields" is refused with this tracker

    def me(self):
        return self.gh("read who is signed in", "api", "user", "-q", ".login").strip()

    def listed(self, action, label, limit, fields):
        found = self.json(action, "issue", "list", "--state", "open", "--label", label, "--limit", str(limit),
                          "--json", fields)
        if not isinstance(found, list):
            raise AdapterError(action, self.NAME, "gh's answer wasn't a list")
        return sorted((as_item(issue) for issue in found), key=lambda i: i["number"])

    def ready(self):
        return self.listed("list ready issues", self.cfg["ready_label"], LIMIT, "number,title,body,labels,assignees")

    def blocked(self):
        return self.listed("list blocked issues", self.cfg["blocked_label"], 1, "number")

    def children(self, number):
        found = self.json("read #{}'s sub-issues".format(number),
                          "api", "repos/{owner}/{repo}/issues/" + str(number) + "/sub_issues?per_page=100")
        if not isinstance(found, list):
            raise AdapterError("read #{}'s sub-issues".format(number), self.NAME, "gh's answer wasn't a list")
        return [as_item(issue) for issue in found]

    def state(self, number):
        return self.gh("read #{}'s state".format(number), "issue", "view", str(number), "--json", "state",
                       "-q", ".state").strip().lower()

    def mark(self, number, add=(), remove=()):
        """Each label its own call, removals first, as the loop always did; every one is tried, and the first
        failure is raised after."""
        failed = None
        for flag, labels in (("--remove-label", remove), ("--add-label", add)):
            for label in labels:
                try:
                    self.gh("change the labels on #{}".format(number), "issue", "edit", str(number), flag, label)
                except AdapterError as err:
                    failed = failed or err
        if failed:
            raise failed

    def comment(self, number, text):
        self.gh("comment on #{}".format(number), "issue", "comment", str(number), "--body", text)

    def fields(self, number):
        return {}


class CodeHost(GitHubSide, repo.CodeHost):
    """GitHub pull requests."""

    PROTECT = ("In the repo's Settings > Branches, protect {} with \"Require a pull request before merging\" and "
               "\"Require status checks to pass\", naming the CI job.")

    def open_pr(self, branch):
        link = self.gh("list {}'s pull requests".format(branch), "pr", "list", "--state", "open", "--head", branch,
                       "--json", "url", "-q", ".[0].url // empty").strip()
        return link or None

    def create_pr(self, base, branch, title, body, item):
        out = self.gh("open a pull request for {}".format(branch), "pr", "create", "--base", base, "--head", branch,
                      "--title", title, "--body", body)
        lines = out.strip().splitlines()
        if not lines:
            raise AdapterError("open a pull request for {}".format(branch), self.NAME, "gh printed no link")
        return lines[-1].strip()

    def pr_state(self, link):
        action = "read {}'s state".format(link)
        words = self.gh(action, "pr", "view", link, "--json", "state,headRefOid,closedAt",
                        "-q", '.state + " " + .headRefOid + " " + (.closedAt // "")').split()
        if len(words) not in (2, 3) or words[0] not in ("OPEN", "MERGED", "CLOSED"):
            raise AdapterError(action, self.NAME, "gh's answer wasn't a state and a commit")
        return words[0].lower(), words[1], words[2] if len(words) == 3 else None

    def protection(self, base):
        """(needs a pull request, how many checks it needs). A branch with no protection is (False, 0); one
        whose protection can't be read is an AdapterError, since that isn't the same as unprotected."""
        action = "read {}'s protection".format(base)
        code, out = self.run(GH + ["api", "repos/{owner}/{repo}/branches/" + base + "/protection"])
        try:
            found = json.loads(out or "null")
        except ValueError:
            found = None
        if code != 0:
            if isinstance(found, dict) and found.get("message") == "Branch not protected":
                return False, 0
            raise AdapterError(action, self.NAME, "no access, no GitHub remote, or the plan doesn't offer it")
        if not isinstance(found, dict):
            raise AdapterError(action, self.NAME, "gh's answer wasn't an object")
        checks = found.get("required_status_checks") or {}
        # GitHub lists each required check twice, in contexts and again in checks, so count names once.
        named = set(checks.get("contexts") or []) | {
            one.get("context") for one in checks.get("checks") or [] if isinstance(one, dict)}
        return "required_pull_request_reviews" in found, len(named)
