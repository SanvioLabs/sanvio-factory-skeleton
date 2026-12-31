"""Whether these tests run in the skeleton's own repo, for a check only it has to keep to.

A factory made from it adds rules and skills of its own, and its loop runs these tests each round, so there such a
check would fail work that has nothing wrong with it.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def ours():
    said = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"], capture_output=True, text=True)
    return bool(re.search(r"[:/]SanvioLabs/sanvio-factory-skeleton(\.git)?/?$", said.stdout.strip()))
