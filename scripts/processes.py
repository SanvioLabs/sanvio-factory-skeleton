"""Whether a loop, or something it started, is still running, for loop.py and anything beside it that asks.

A running loop holds the operating system's lock on .loop/lock.guard, and its PID is in .loop/lock. try_lock() takes
that lock, guard_text() is what the guard holds, and running() reads both without disturbing them. pid_alive() and
started_at() tell a process from a later one that has its PID, and stop_on_signals() lets the loop end what it started.

An extension can ask through loop.py, as loop.running(folder), which works with a factory from before this file.
Not run by itself. Standard library only, Python 3.9+.
"""
import errno
import os
import platform
import signal
import stat
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from hooks import on_windows


def kernel32():
    """Windows' kernel32, typed for pid_alive. Its own function, so a test can stand one in."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    k32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(ctypes.c_ulonglong),) * 4
    return k32


def pid_alive(pid):
    """Whether a process with this pid is running. One we may not look at, another user's, counts as running.

    On Windows it asks kernel32 and never calls os.kill, which there ends the process whatever the signal."""
    if not on_windows():
        try:
            os.kill(pid, 0)
        except PermissionError:
            return True  # it exists and belongs to someone else
        except OSError:  # ProcessLookupError among them
            return False
        return True
    import ctypes
    from ctypes import wintypes
    k32 = kernel32()
    handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return k32.GetLastError() == 5  # ERROR_ACCESS_DENIED: it exists and isn't ours
    try:
        code = wintypes.DWORD()
        k32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value == 259  # STILL_ACTIVE
    finally:
        k32.CloseHandle(handle)


def try_lock(handle):
    """Take the operating system's lock on an open file: False when another handle has it, in this process or any
    other. It goes when the handle is closed or its process ends, however it ends. OSError when it can't be asked."""
    try:
        if on_windows():
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as err:
        if err.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            return False
        raise
    return True


def guard_text(pid):
    """What a running loop keeps in lock.guard: its PID, then this machine's name. A container has its own name, and
    PIDs that mean nothing out here, so running() can tell a loop that died here from one it can't see."""
    return "{} {}".format(pid, platform.node()).encode("utf-8")


def running(folder):
    """Whether a loop is running on this state folder (.loop, or a project's in .loop/projects): True, False, or None
    when it can't tell. For anything outside the loop that asks, such as an extension: `lock` alone can't say.

    None is a lock file nobody here holds, unless its loop died on this machine: it can be a loop in a container or on
    another machine, or one that an older version left behind. It writes nothing, and holds the guard only to look."""
    folder = Path(folder)
    if not (folder / "lock").exists():
        return False
    try:
        if not all(stat.S_ISREG(os.lstat(folder / name).st_mode) for name in ("lock", "lock.guard")):
            return None  # not the loop's, and a pipe would hold whoever opens it
        with (folder / "lock.guard").open("rb") as guard:
            for _ in range(5):  # someone else's look holds it too, for an instant
                if try_lock(guard):
                    break
                time.sleep(0.02)
            else:
                return True
            holder = (folder / "lock").read_text().strip()
            guard.seek(0)
            return False if holder.isdigit() and guard.read() == guard_text(holder) else None
    except FileNotFoundError:  # it ended while this looked, or it's from before there was a guard
        return None if (folder / "lock").exists() else False
    except (OSError, ValueError, ImportError):
        return None


def started_at(pid):
    """When process pid started, in seconds since the epoch, or None when that can't be read. POSIX reads it
    from ps, to the second; Windows from kernel32's GetProcessTimes."""
    if on_windows():
        import ctypes
        k32 = kernel32()
        handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            times = [ctypes.c_ulonglong() for _ in range(4)]
            if not k32.GetProcessTimes(handle, *[ctypes.byref(x) for x in times]):
                return None
            return (times[0].value - 116444736000000000) / 1e7  # FILETIME counts 100ns from 1601
        finally:
            k32.CloseHandle(handle)
    try:
        out = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=10,
                             env=dict(os.environ, LC_ALL="C")).stdout.strip()
        return time.mktime(time.strptime(out, "%a %b %d %H:%M:%S %Y"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


@contextmanager
def stop_on_signals():
    """While the loop runs, SIGTERM and SIGHUP (a closed terminal) end it the way Ctrl-C does, so the command
    it's waiting on is ended first. A SIGKILL can't be caught: recover() ends what it left on the next run."""
    names = [n for n in ("SIGTERM", "SIGHUP") if hasattr(signal, n)]

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    before = {}
    for name in names:
        try:
            before[name] = signal.signal(getattr(signal, name), stop)
        except ValueError:  # not the main thread: leave signals as they are
            pass
    try:
        yield
    finally:
        for name, handler in before.items():
            signal.signal(getattr(signal, name), handler)
