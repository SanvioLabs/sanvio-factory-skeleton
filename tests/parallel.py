"""Opt-in process runner for the skeleton's independent unittest cases. Run from the repo root."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


def cases(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test


def worker(batch, receipt):
    ran = []

    class Record(unittest.TextTestResult):
        def startTest(self, test):
            ran.append(test.id())
            super().startTest(test)

    runner = unittest.TextTestRunner(resultclass=Record, warnings=None if sys.warnoptions else "default")
    result = runner.run(unittest.TestSuite(batch))
    if not result.wasSuccessful():
        return 1
    skipped = [(test.id(), reason) for test, reason in result.skipped]
    Path(receipt).write_text(json.dumps([ran, skipped]), encoding="utf-8")
    return 0


def check(folder, workers, ids):
    skipped = []
    failed = False
    for i, proc in enumerate(workers):
        log = (folder / f"{i}.log").read_text(encoding="utf-8", errors="replace")
        print(f"Worker {i + 1}\n{log}", file=sys.stderr)
        try:
            ran, skips = json.loads((folder / f"{i}.json").read_text(encoding="utf-8"))
            if proc.returncode or ran != ids[i::len(workers)] or not isinstance(skips, list):
                raise ValueError
            skipped.extend(skips)
        except (OSError, ValueError, TypeError):
            print(f"Worker {i + 1} failed or returned incomplete results (exit {proc.returncode})", file=sys.stderr)
            failed = True
    return None if failed else skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workers", type=int, choices=range(1, 9))
    parser.add_argument("--worker", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--receipt", help=argparse.SUPPRESS)
    args = parser.parse_args()
    start = time.monotonic()
    tests = list(cases(unittest.defaultTestLoader.discover("tests")))
    ids = [test.id() for test in tests]
    if not ids or len(ids) != len(set(ids)):
        parser.error("empty or duplicate test inventory")
    if args.worker is not None:
        if not args.receipt or not 0 <= args.worker < min(args.workers, len(ids)):
            parser.error("invalid worker request")
        return worker(tests[args.worker::args.workers], args.receipt)
    count = min(args.workers, len(ids))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        workers = []
        try:
            for i in range(count):
                scratch = folder / str(i)
                scratch.mkdir()
                env = dict(os.environ, TMPDIR=str(scratch), TMP=str(scratch), TEMP=str(scratch), PYTHONIOENCODING="utf-8")
                cmd = [sys.executable, __file__, str(count), "--worker", str(i), "--receipt", str(folder / f"{i}.json")]
                with (folder / f"{i}.log").open("wb") as log:
                    workers.append(subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT))
            for proc in workers:
                proc.wait()
        finally:
            for proc in workers:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait()
        skipped = check(folder, workers, ids)
    if skipped is None:
        return 1
    for name, why in skipped:
        print(f"Skipped {name}: {why}", file=sys.stderr)
    print(f"Ran {len(ids)} tests in {time.monotonic() - start:.3f}s", file=sys.stderr)
    print(f"OK (skipped={len(skipped)})" if skipped else "OK", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
