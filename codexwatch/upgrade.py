"""Noticing that codexwatch was upgraded while it was running.

The dashboard and the tray run for weeks. After `pipx upgrade codexwatch-cli`
the process that is already running keeps the old code, and the shortcut that
opens the dashboard finds it still answering, so the upgrade would only show
after the next restart of the computer. Each of them compares the version on
disk with its own every time it reads the logs, and starts itself again when
they differ.
"""

from __future__ import annotations

import os
import re
import sys

from . import __version__

HERE = os.path.dirname(os.path.abspath(__file__))


def installed_version() -> str | None:
    """The version of the files on disk, or None while an installer has them out of place."""
    try:
        with open(os.path.join(HERE, "__init__.py"), encoding="utf-8") as f:
            m = re.search(r'^__version__ = "([^"]+)"', f.read(), re.M)
    except (OSError, ValueError):
        return None
    return m.group(1) if m else None


class Watch:
    """Says when to start again: the same other version seen on two looks in a row, so an
    installer that is still writing files has finished."""

    def __init__(self):
        self.seen: str | None = None

    def due(self) -> bool:
        # Windows has no exec that keeps the process, and a demo would write its logs anew.
        if os.name == "nt" or os.environ.get("CODEXWATCH_DEMO"):
            return False
        found = installed_version()
        other = found if found != __version__ else None
        ready = other is not None and other == self.seen
        self.seen = other
        return ready


def restart() -> None:
    """Replace this process with the installed version, same command and process id. Returns
    only if that could not be done, and then the old version carries on."""
    env = dict(os.environ, CODEXWATCH_NO_BROWSER="1")
    parent = os.path.dirname(HERE)
    if parent not in (env.get("PYTHONPATH") or "").split(os.pathsep):
        env["PYTHONPATH"] = parent + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    sys.stdout.flush()
    try:
        os.execve(sys.executable, [sys.executable, "-m", "codexwatch", *sys.argv[1:]], env)
    except OSError:
        pass
