#!/usr/bin/env python3
"""Send one of the loop's events somewhere: a file, an HTTP endpoint, or both.

    python3 scripts/export.py [--file PATH] [--url URL [--token-env NAME]]

It's a hook (README.md, *Hooks*): the loop gives it an event on stdin. In loop.json, for one record when an issue
ends and another when its pull request is merged or closed:

    "hooks": [
      {"at": "post:issue", "run": "python3 scripts/export.py --file metrics.jsonl"},
      {"at": "post:pr",    "run": "python3 scripts/export.py --file metrics.jsonl"}
    ]

--file appends one JSON line, relative to the factory's root. --url POSTs the same object, with the value of the
environment variable --token-env names as a bearer token. A URL is https, or http to this machine, and a redirect
is refused, so the token goes only to the host you named. The record holds numbers and states, and no path.
It exits 1 when either couldn't be done, saying why on stderr, never with the token or the URL. Nothing is retried.
Standard library only, Python 3.9+.

From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

URL = re.compile(r"^(https://|http://(127\.0\.0\.1|localhost)(:\d+)?(/|$))")
# The record's key, and the event's.
FIELDS = (("at", "at"), ("time", "time"), ("repo", "repo"), ("issue", "issue"), ("outcome", "outcome"),
          ("rounds", "round"), ("cost_usd", "cost_usd"), ("cost_estimated", "cost_estimated"), ("minutes", "minutes"), ("tests", "tests"),
          ("review", "review"), ("pr", "pr"), ("pr_closed_at", "pr_closed_at"))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # urllib then raises it as an HTTPError


def post(url, line, token):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    asked = urllib.request.Request(url, data=line.encode("utf-8"), headers=headers, method="POST")
    urllib.request.build_opener(NoRedirect).open(asked, timeout=10).close()


def main(argv=None, stdin=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--file", help="append the record to this file")
    parser.add_argument("--url", help="POST the record to this URL")
    parser.add_argument("--token-env", help="the environment variable that holds the URL's bearer token")
    args = parser.parse_args(argv)
    if not args.file and not args.url:
        parser.error("name a --file, a --url or both")
    if args.url and not URL.match(args.url):
        parser.error("--url must start https://, or http://127.0.0.1 or http://localhost for one on this machine")
    try:
        event = json.load(stdin or sys.stdin)
        line = json.dumps({key: event.get(name) for key, name in FIELDS}, sort_keys=True)
    except (ValueError, AttributeError):
        print("export: stdin isn't one of the loop's events", file=sys.stderr)
        return 1
    failed = False
    if args.file:
        try:
            path = Path(args.file).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError as err:
            print("export: could not write the file: {}".format(err), file=sys.stderr)
            failed = True
    if args.url:
        token = os.environ.get(args.token_env) if args.token_env else None
        if args.token_env and not token:
            print("export: {} isn't set, so nothing was sent".format(args.token_env), file=sys.stderr)
            return 1
        try:
            post(args.url, line, token)
        except Exception as err:  # any failure to send; its text can hold the URL, so only its kind is said
            print("export: could not send to the endpoint ({}{})".format(
                type(err).__name__, " {}".format(err.code) if hasattr(err, "code") else ""), file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
