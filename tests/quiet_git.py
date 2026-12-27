"""Import this in a test that makes a git repo in a temporary folder: git then does no upkeep of its own there.

After a commit, a fetch or a push received, git starts `git maintenance run --auto --detach`, which goes on after the
command has returned. Once a repo holds about 100 loose objects it repacks them, and a test that removes its folder
meanwhile fails with "Directory not empty: 'objects'". It's a setting in a config file, since git drops settings
passed in the environment when it starts the other end of a local push. That file takes in your own config first, so
your name, and anything else a test relied on, is still there. One import covers every test in the run. receive.autogc
is for an older git, such as 2.39, whose end of a push starts `git gc --auto` whatever the other two say.
"""
import atexit
import os
import shutil
import tempfile
from pathlib import Path

folder = tempfile.mkdtemp(prefix="sanvio-git-")
atexit.register(shutil.rmtree, folder, ignore_errors=True)
yours = [os.environ["GIT_CONFIG_GLOBAL"]] if os.environ.get("GIT_CONFIG_GLOBAL") else [
    (os.environ.get("XDG_CONFIG_HOME") or "~/.config") + "/git/config", "~/.gitconfig"]
config = Path(folder) / "gitconfig"
config.write_text("".join('[include]\n\tpath = "{}"\n'.format(Path(path).as_posix()) for path in yours)
                  + "[maintenance]\n\tauto = false\n[gc]\n\tauto = 0\n[receive]\n\tautogc = false\n", encoding="utf-8")
os.environ["GIT_CONFIG_GLOBAL"] = str(config)
