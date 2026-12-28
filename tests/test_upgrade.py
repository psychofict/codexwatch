"""A dashboard or tray left running through an upgrade."""

import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from codexwatch import server, upgrade


@pytest.fixture
def disk(monkeypatch):
    """What version the files on disk say they are."""
    seen = {"v": upgrade.__version__}
    monkeypatch.setattr(upgrade, "installed_version", lambda: seen["v"])
    monkeypatch.setattr(upgrade.os, "name", "posix")
    monkeypatch.delenv("CODEXWATCH_DEMO", raising=False)
    return seen


def test_the_version_on_disk_is_read_from_the_package():
    assert upgrade.installed_version() == upgrade.__version__


def test_due_once_the_new_version_has_settled(disk):
    w = upgrade.Watch()
    assert not w.due() and not w.due()
    disk["v"] = "99.0"
    assert not w.due()  # an installer may still be writing files
    disk["v"] = None
    assert not w.due()  # and take them away for a moment
    disk["v"] = "99.0"
    assert not w.due()
    assert w.due()


def test_never_due_in_the_demo(disk, monkeypatch):
    monkeypatch.setenv("CODEXWATCH_DEMO", "1")
    disk["v"] = "99.0"
    w = upgrade.Watch()
    assert not w.due() and not w.due()


def test_restart_runs_the_same_command_without_a_browser(monkeypatch):
    got = {}
    monkeypatch.setattr(upgrade.os, "execve", lambda exe, argv, env: got.update(exe=exe, argv=argv, env=env))
    monkeypatch.setattr(sys, "argv", ["/usr/bin/codexwatch", "dashboard", "--port", "7900"])
    upgrade.restart()
    assert got["argv"] == [sys.executable, "-m", "codexwatch", "dashboard", "--port", "7900"]
    assert got["env"]["CODEXWATCH_NO_BROWSER"] == "1"
    assert os.path.dirname(upgrade.HERE) in got["env"]["PYTHONPATH"].split(os.pathsep)


class Old(BaseHTTPRequestHandler):
    """A dashboard from 1.0.3 or earlier: it names itself and nothing else."""

    server_version = "codexwatch/1.0.2"

    def do_HEAD(self):  # noqa: N802 - http.server API
        self.send_response(200)
        self.end_headers()

    def log_message(self, *a):
        pass


def test_a_launch_opens_its_own_version_and_never_an_older_one(env, monkeypatch, capsys):
    monkeypatch.setattr(server, "PORTS", 2)
    for _ in range(20):  # two free ports in a row
        a = ThreadingHTTPServer(("127.0.0.1", 0), Old)
        port = a.server_address[1]
        try:
            b = ThreadingHTTPServer(("127.0.0.1", port + 1), server.Handler)
            break
        except OSError:
            a.server_close()
    server.Handler.hosts = {f"127.0.0.1:{port + 1}"}
    for s in (a, b):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        assert server.running_dashboard(port) == f"http://127.0.0.1:{port + 1}/"
        assert f"http://127.0.0.1:{port}/" in capsys.readouterr().out
    finally:
        for s in (a, b):
            s.shutdown()
            s.server_close()
    assert server.running_dashboard(port) is None


def test_identity_is_per_version_and_history(env, monkeypatch):
    one = server.identity()
    monkeypatch.setenv("CODEXWATCH_DIR", str(env / "other"))
    two = server.identity()
    monkeypatch.setattr(server, "__version__", "99.0")
    assert len({one, two, server.identity()}) == 3
