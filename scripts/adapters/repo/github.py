"""GitHub as the loop's tracker and code host, through the gh CLI (SPEC-008 REQ-003). The default for both.

Each call is the one the loop made itself before adapters, so a factory on GitHub works as it did. gh picks the
repository from the checkout's remotes, an `upstream` one first unless `gh repo set-default` names one, so
check_setup.py fails unless it's origin's. Its sign-in is gh's own.
From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import json
import re

from adapters import AdapterError, repo

GH = ["gh"]
LIMIT = 1000  # the most issues one list asks for: a low cap would hide the oldest ready issue


class GitHubSide:
    NAME = "github"
    TOOLS = ("gh",)
    SIGN_IN = "gh auth login"

    def signed_in(self):
        """gh's exit code alone: 4 is its own code for signed out. Its output is never read or said, and rate_limit
        answers any token that works, a GitHub App's among them."""
        code, _ = self.run(GH + ["api", "rate_limit", "--silent"])
        if code == 0:
            return True
        return "gh is signed out" if code == 4 else ("couldn't use gh's sign-in: it has expired or was refused, or "
                                                     "GitHub can't be reached from here")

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


def valid_child(issue):
    """Can the loop tell which child this is and whether it may work it?"""
    if not isinstance(issue, dict) or type(issue.get("number")) is not int or issue["number"] <= 0:
        return False
    state = str(issue.get("state")).lower()
    if state not in ("open", "closed"):
        return False
    for field, key in (("labels", "name"), ("assignees", "login")):
        entries = issue.get(field, [] if state == "closed" else None)
        if not isinstance(entries, list) or not all(
                isinstance(entry, dict) and isinstance(entry.get(key), str) for entry in entries):
            return False
    return True


class Tracker(GitHubSide, repo.Tracker):
    """GitHub Issues: labels are the markers, sub-issues an epic's children."""

    has_fields = False  # GitHub issues have no custom fields, so loop.json's "fields" is refused with this tracker
    NEW_MARKER = "gh label create {}"

    def markers(self):
        found = self.json("list the labels", "label", "list", "--limit", str(LIMIT), "--json", "name")
        if not isinstance(found, list):
            raise AdapterError("list the labels", self.NAME, "gh's answer wasn't a list")
        return [label["name"] for label in found]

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
        return self.listed("list blocked issues", self.cfg["blocked_label"], LIMIT, "number,title")

    def item(self, number):
        action = "read #{}".format(number)
        found = self.json(action, "issue", "view", str(number), "--json",
                          "number,title,body,labels,assignees,state,url,comments")
        if not isinstance(found, dict) or found.get("number") != number or not isinstance(found.get("comments"), list):
            raise AdapterError(action, self.NAME, "gh's answer wasn't the issue")
        if re.search(r"/pull/\d+\Z", str(found.get("url"))):  # gh issue view answers for one too
            raise AdapterError(action, self.NAME, "it's a pull request, not an issue")
        return dict(as_item(found), url=found.get("url") or "", comments=[
            {"author": (said.get("author") or {}).get("login") or "", "at": said.get("createdAt") or "",
             "body": said.get("body") or ""} for said in found["comments"]])

    def related(self, action, number, what):
        """The issues GitHub lists under this one's what."""
        try:
            found = self.json(action, "api", "repos/{owner}/{repo}/issues/" + str(number) + what + "?per_page=100")
        except AdapterError as err:
            # A GitHub Enterprise Server from before it had them has none to list. The status can be cut off the end.
            if '"message":"Not Found"' in err.why or "(HTTP 404)" in err.why:
                return []
            raise
        if not isinstance(found, list):
            raise AdapterError(action, self.NAME, "gh's answer wasn't a list")
        return found

    def blockers(self, number):
        action = "read #{}'s blockers".format(number)
        named = []
        for one in self.related(action, number, "/dependencies/blocked_by"):
            one = one if isinstance(one, dict) else {}
            state, home = str(one.get("state")).lower(), re.search(r"/repos/([\w.-]+/[\w.-]+)\Z", str(one.get("repository_url")))
            if type(one.get("number")) is not int or state not in ("open", "closed") or not home:
                raise AdapterError(action, self.NAME, "gh returned an unreadable blocker")
            if state == "open":
                named.append((home.group(1), one["number"]))
        here = self.gh(action, "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner").strip() if named else ""
        return ["{}#{}".format("" if home.lower() == here.lower() else home, blocker) for home, blocker in named]

    def children(self, number):
        action = "read #{}'s sub-issues".format(number)
        found = self.related(action, number, "/sub_issues")
        if not all(valid_child(issue) for issue in found):
            raise AdapterError(action, self.NAME, "gh returned an unreadable sub-issue")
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
    NO_PLAN = ("Move to a GitHub plan that has it, or make the repo public if nothing in it is private. Until then, "
               "read the checks on each pull request yourself before you merge it.")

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

    def home(self):
        return self.gh("read the repo's address", "repo", "view", "--json", "url", "-q", ".url").strip()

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
            said = str(found.get("message") or "") if isinstance(found, dict) else ""
            if said == "Branch not protected":
                return False, 0
            if said.startswith("Upgrade to GitHub"):
                raise AdapterError(action, self.NAME, "this GitHub plan doesn't offer it for a private repo",
                                   self.NO_PLAN)
            if said == "Branch not found":
                raise AdapterError(action, self.NAME, "there's no {} branch on GitHub".format(base),
                                   "git push -u origin " + base)
            raise AdapterError(action, self.NAME, "no access to it, or no GitHub remote")
        if not isinstance(found, dict):
            raise AdapterError(action, self.NAME, "gh's answer wasn't an object")
        checks = found.get("required_status_checks") or {}
        # GitHub lists each required check twice, in contexts and again in checks, so count names once.
        named = set(checks.get("contexts") or []) | {
            one.get("context") for one in checks.get("checks") or [] if isinstance(one, dict)}
        return "required_pull_request_reviews" in found, len(named)
