"""Launcher regressions: reject invalid setup, bound readiness, clean up children."""

import socket
import subprocess
import sys
from unittest.mock import Mock

import pytest

import run


@pytest.mark.parametrize(
    "args",
    [
        ["--api-port", "8000", "--ui-port", "8000"],
        ["--api-port", "80"],
        ["--ui-port", "65536"],
    ],
)
def test_invalid_ports_never_start_children(monkeypatch, args):
    popen = Mock()
    monkeypatch.setattr(sys, "argv", ["run.py", *args])
    monkeypatch.setattr(run.subprocess, "Popen", popen)
    with pytest.raises(SystemExit) as error:
        run.main()
    assert error.value.code == 2
    popen.assert_not_called()


def test_occupied_port_does_not_start_children(monkeypatch):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        popen = Mock()
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run.py",
                "--api-port",
                str(port),
                "--ui-port",
                str(port + 1 if port < 65535 else port - 1),
            ],
        )
        monkeypatch.setattr(run.subprocess, "Popen", popen)
        with pytest.raises(SystemExit) as error:
            run.main()
        assert error.value.code == 2
        popen.assert_not_called()


def test_readiness_stops_when_child_exits(monkeypatch):
    process = Mock()
    process.poll.return_value = 1
    request = Mock()
    monkeypatch.setattr(run.urllib.request, "urlopen", request)
    assert not run.wait_for_service(process, "http://127.0.0.1:8000/health")
    request.assert_not_called()


def test_readiness_timeout_is_elapsed_time(monkeypatch):
    process = Mock()
    process.poll.return_value = None
    clock = [0.0]
    monkeypatch.setattr(run.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(run.time, "sleep", lambda delay: clock.__setitem__(0, clock[0] + delay))

    def no_response(url, timeout):
        clock[0] += timeout
        raise TimeoutError()

    monkeypatch.setattr(run.urllib.request, "urlopen", no_response)
    assert not run.wait_for_service(process, "http://127.0.0.1:8000/health", timeout=3)
    assert clock[0] == 3


@pytest.mark.parametrize("ready, expected_children", [([False], 1), ([True, False], 2)])
def test_failed_readiness_cleans_up_started_children(monkeypatch, ready, expected_children):
    children = [Mock(), Mock()]
    for child in children:
        child.poll.return_value = None
    popen = Mock(side_effect=children)
    monkeypatch.setattr(sys, "argv", ["run.py", "--no-browser"])
    monkeypatch.setattr(run, "port_available", lambda port: True)
    monkeypatch.setattr(run, "wait_for_service", Mock(side_effect=ready))
    monkeypatch.setattr(run.subprocess, "Popen", popen)
    assert run.main() == 1
    assert popen.call_count == expected_children
    for child in children[:expected_children]:
        child.terminate.assert_called_once()
        child.wait.assert_called_once_with(timeout=5)


def test_interrupt_cleans_up_and_kills_unresponsive_child(monkeypatch):
    api, ui = Mock(), Mock()
    for child in (api, ui):
        child.poll.return_value = None
    ui.wait.side_effect = [subprocess.TimeoutExpired("streamlit", 5), 0]
    monkeypatch.setattr(sys, "argv", ["run.py", "--no-browser"])
    monkeypatch.setattr(run, "port_available", lambda port: True)
    monkeypatch.setattr(run, "wait_for_service", lambda *args: True)
    monkeypatch.setattr(run.subprocess, "Popen", Mock(side_effect=[api, ui]))
    monkeypatch.setattr(run.time, "sleep", Mock(side_effect=KeyboardInterrupt))
    assert run.main() == 0
    api.terminate.assert_called_once()
    ui.terminate.assert_called_once()
    ui.kill.assert_called_once()
    assert ui.wait.call_count == 2
