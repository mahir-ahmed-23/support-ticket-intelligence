"""Launch the local API and interface with one command: python run.py."""

from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def port_available(port: int) -> bool:
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def wait_for_service(process: subprocess.Popen, url: str, timeout: float = 30) -> bool:
    """Bound readiness by elapsed time, including connection attempts."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(
                url, timeout=min(1, max(0.01, deadline - time.monotonic()))
            ) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError):
            pass
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(0.25, remaining))
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Support Desk locally. Press Ctrl+C to stop.")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--ui-port", type=int, default=8501)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.api_port == args.ui_port:
        parser.error("The API and interface need different ports.")
    for port in (args.api_port, args.ui_port):
        if not 1024 <= port <= 65535:
            parser.error("Choose port numbers between 1024 and 65535.")
        if not port_available(port):
            parser.error(
                f"Port {port} is already in use. Select another with --api-port or --ui-port."
            )
    env = os.environ.copy()
    env["SUPPORTDESK_API_URL"] = f"http://127.0.0.1:{args.api_port}"
    processes: list[subprocess.Popen] = []
    try:
        api = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "supportdesk.api:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(args.api_port),
            ],
            cwd=ROOT,
            env=env,
        )
        processes.append(api)
        if not wait_for_service(api, env["SUPPORTDESK_API_URL"] + "/health"):
            print(
                "The API stopped or did not become ready within 30 seconds. Check the logs above."
            )
            return 1
        ui = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.address",
                "127.0.0.1",
                "--server.port",
                str(args.ui_port),
                "--server.headless",
                "true",
                "--browser.gatherUsageStats",
                "false",
            ],
            cwd=ROOT,
            env=env,
        )
        processes.append(ui)
        url = f"http://127.0.0.1:{args.ui_port}"
        if not wait_for_service(ui, url + "/_stcore/health"):
            print(
                "The interface stopped or did not become ready within 30 seconds. Check the logs above."
            )
            return 1
        print(
            f"\nSupport Desk: {url}\nAPI documentation: {env['SUPPORTDESK_API_URL']}/docs\nPress Ctrl+C here to stop both services.\n",
            flush=True,
        )
        if not args.no_browser:
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                print("A browser could not be opened automatically. Open the URL above manually.")
        while all(p.poll() is None for p in processes):
            time.sleep(0.5)
        print("One of the services stopped. Check the logs above.")
        return 1
    except KeyboardInterrupt:
        print("\nStopping Support Desk.")
        return 0
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
        for process in reversed(processes):
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
