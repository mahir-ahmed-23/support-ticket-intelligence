"""Run an optional real-browser review against an isolated fictional demo.

Install requirements.txt and requirements-browser.txt, then run:
    python -m playwright install chromium
    python scripts/browser_review.py

GitHub Actions also runs this journey in an isolated Ubuntu runner. Check its
actual result and docs/BROWSER_REVIEW.md; a successful run still needs visual
inspection and does not establish accessibility conformance.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import version as package_version
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def unused_port() -> int:
    # The bind is released for the child service. Startup detects a race if a
    # different process takes the port before the service opens it.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for_service(url: str, process: subprocess.Popen, timeout: int = 40) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"The demo service exited while starting {url}.")
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(0.15)
    raise RuntimeError(f"The demo service did not become ready: {url}")


def stop_services(processes: list[subprocess.Popen]) -> None:
    for process in reversed(processes):
        if process.poll() is None:
            process.terminate()
    for process in reversed(processes):
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


@contextmanager
def isolated_workspace(processes: list[subprocess.Popen]):
    # Stop children before deleting the SQLite directory, including when startup
    # fails. This ordering also matters on Windows, which locks open DB files.
    with TemporaryDirectory(prefix="supportdesk-browser-") as directory:
        try:
            yield directory
        finally:
            stop_services(processes)


def show_navigation(page) -> None:
    expand = page.get_by_role("button", name="Expand sidebar", exact=True)
    if expand.is_visible():
        expand.click()
    page.get_by_test_id("stSidebar").get_by_text("Work queue", exact=True).wait_for(state="visible")


def hide_mobile_navigation(page, mobile: bool) -> None:
    if mobile:
        from playwright.sync_api import expect

        collapse = page.get_by_role("button", name="Collapse sidebar", exact=True)
        if collapse.is_visible():
            collapse.click()
        # Wait for the closing transition; a click returning does not mean the
        # overlay is already clear of the form underneath it.
        expect(page.get_by_test_id("stSidebar")).not_to_be_in_viewport()


def navigate(page, name: str, expected_text: str, mobile: bool) -> None:
    from playwright.sync_api import expect

    show_navigation(page)
    # Streamlit visually overlays the native radio input with its styled label.
    # Click that visible label as a user would, then verify the actual selection.
    sidebar = page.get_by_test_id("stSidebar")
    sidebar.get_by_text(name, exact=True).click()
    expect(sidebar.get_by_role("radio", name=name, exact=True)).to_be_checked()
    page.get_by_text(expected_text, exact=True).first.wait_for(state="visible")
    hide_mobile_navigation(page, mobile)


def capture(page, directory: Path, name: str, report: dict, *, at_top: bool = True) -> None:
    from playwright.sync_api import expect

    # A visible form button can precede Streamlit's hydrated inputs and fonts.
    # Wait for actual completion instead of using a fixed screenshot delay.
    expect(page.get_by_test_id("stApp")).to_have_attribute(
        "data-test-script-state", "notRunning", timeout=20000
    )
    expect(page.locator('[data-testid="stSkeletonElement"]:visible')).to_have_count(0)
    page.evaluate("() => document.fonts.ready.then(() => true)")
    if at_top:
        # Streamlit scrolls its main region independently of the document.
        # Reset normal screen captures after locator actions auto-scroll.
        page.get_by_test_id("stMain").evaluate(
            "element => element.scrollTo({top: 0, left: 0, behavior: 'instant'})"
        )
        page.wait_for_function("document.querySelector('[data-testid=\"stMain\"]').scrollTop === 0")
    # Let the completed layout paint before recording its visible pixels.
    page.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    # Streamlit exception output is an application failure even when HTTP is 200.
    has_application_error = bool(page.get_by_test_id("stException").count())
    page.screenshot(path=str(directory / f"{name}.png"), full_page=True)
    layout = page.evaluate("""() => ({
      viewport: {width: innerWidth, height: innerHeight},
      documentWidth: document.documentElement.scrollWidth,
      documentClientWidth: document.documentElement.clientWidth,
      mainWidth: document.querySelector('[data-testid="stMain"]')?.scrollWidth ?? null,
      mainClientWidth: document.querySelector('[data-testid="stMain"]')?.clientWidth ?? null,
      mainHeight: document.querySelector('[data-testid="stMain"]')?.scrollHeight ?? null,
      mainClientHeight: document.querySelector('[data-testid="stMain"]')?.clientHeight ?? null
    })""")
    layout["horizontal_overflow"] = layout["documentWidth"] > layout["documentClientWidth"] + 2 or (
        layout["mainWidth"] is not None and layout["mainWidth"] > layout["mainClientWidth"] + 2
    )
    report["captures"].append(
        {
            "file": f"{name}.png",
            "application_error": has_application_error,
            **layout,
        }
    )
    if has_application_error:
        raise RuntimeError(f"Streamlit displayed an exception on {name}.")


def inspect_viewport(
    browser,
    url: str,
    directory: Path,
    name: str,
    width: int,
    height: int,
    record: bool,
    report: dict,
) -> None:
    from playwright.sync_api import expect

    mobile = width < 700
    options = {
        "viewport": {"width": width, "height": height},
        "device_scale_factor": 1,
        "locale": "en-CA",
        "timezone_id": "UTC",
    }
    if record:
        options["record_video_dir"] = str(directory / "video")
        options["record_video_size"] = {"width": width, "height": height}
    context = browser.new_context(**options)
    page = context.new_page()
    page.set_default_timeout(20000)
    page_errors: list[str] = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    try:
        page.goto(url, wait_until="domcontentloaded")
        page.get_by_role("button", name="Sign in", exact=True).wait_for(state="visible")
        page.get_by_role("combobox", name="Demo account", exact=True).wait_for(state="visible")
        expect(page.get_by_label("Username", exact=True)).to_have_value("sam.supervisor")
        expect(page.get_by_label("Password", exact=True)).to_have_value("LearnDesk!2026")
        capture(page, directory, f"{name}-01-login", report)
        # The default selected account is the fictional supervisor. Filling the
        # fields explicitly makes this independent of browser autofill state.
        page.get_by_label("Username", exact=True).fill("sam.supervisor")
        page.keyboard.press("Tab")
        password = page.get_by_label("Password", exact=True)
        if not password.evaluate("element => element === document.activeElement"):
            raise RuntimeError("Tab from Username did not reach the Password input.")
        password.fill("LearnDesk!2026")
        password.press("Enter")
        page.get_by_text("Open tickets", exact=True).wait_for(state="visible")
        report["keyboard_checks"].append(
            {
                "viewport": name,
                "status": "passed",
                "scenario": "Tab from Username to Password; Enter submits sign-in",
            }
        )
        hide_mobile_navigation(page, mobile)
        capture(page, directory, f"{name}-02-queue", report)

        # A seeded ticket gives a reproducible detail screen with no private data.
        page.get_by_role("button", name="Open ticket ↗", exact=True).first.click()
        page.get_by_role("tab", name="Conversation", exact=True).wait_for(state="visible")
        capture(page, directory, f"{name}-03-ticket", report)
        page.get_by_role("tab", name="Change history", exact=True).click()
        capture(page, directory, f"{name}-04-history", report)

        navigate(page, "Insights", "Operational insights", mobile)
        page.get_by_test_id("stPlotlyChart").first.wait_for(state="visible")
        capture(page, directory, f"{name}-05-insights", report)
        navigate(page, "Model Lab", "Performance by category", mobile)
        # Dataframes are lazy React/canvas components. Server-script completion
        # alone can leave their loading placeholders in an otherwise ready page.
        frames = page.locator('[data-testid="stDataFrame"]:visible')
        # The baseline comparison and per-category results are the two visible
        # tables; the split table remains inside its collapsed expander.
        expect(frames).to_have_count(2)
        for index in range(frames.count()):
            frame = frames.nth(index)
            frame.scroll_into_view_if_needed()
            canvas = frame.get_by_test_id("data-grid-canvas")
            expect(canvas).to_be_visible()
            # Streamlit can disable Glide's optional accessibility grid. The
            # actual painted canvas, not that optional tree, proves loading.
            page.wait_for_function(
                "canvas => canvas.width > 0 && canvas.height > 0",
                arg=canvas.element_handle(),
            )
        capture(page, directory, f"{name}-06-model", report)

        navigate(page, "Submit ticket", "Short title", mobile)
        page.get_by_label("Short title", exact=True).fill(
            "Text overlaps when the browser window is resized"
        )
        page.get_by_label("What happened?", exact=True).fill(
            "Open the settings page "
            "and resize the window. The text overlaps the save button instead "
            "of wrapping within its panel."
        )
        capture(page, directory, f"{name}-07-submit", report)
        page.get_by_role("button", name="Submit ticket", exact=True).click()
        page.get_by_role("tab", name="Conversation", exact=True).wait_for(state="visible")
        page.get_by_text("User-submitted ticket", exact=True).wait_for(state="visible")
        capture(page, directory, f"{name}-08-created", report)

        # Exercise valid long content, including an unbroken diagnostic value.
        # The saved text must remain literal and controls must remain reachable.
        long_comment = (
            "Fictional diagnostic update. The settings panel still overlaps after "
            "resizing, even with the default browser profile. Diagnostic token: "
            + "sample_" * 30
            + ". Next step: compare the panel with the default configuration."
        )
        page.get_by_label("Add an update", exact=True).fill(long_comment)
        page.get_by_role("button", name="Post update", exact=True).click()
        page.get_by_text("Your update was posted.", exact=True).wait_for(state="visible")
        # A textarea's draft text can also match get_by_text. Require the saved
        # conversation element and an empty editor after confirmed success.
        saved_comment = page.get_by_test_id("stText").filter(has_text=long_comment)
        saved_comment.wait_for(state="visible")
        expect(saved_comment).to_have_text(long_comment)
        expect(page.get_by_label("Add an update", exact=True)).to_have_value("")
        saved_comment.scroll_into_view_if_needed()
        capture(page, directory, f"{name}-09-long-comment", report, at_top=False)
        report["long_content_checks"].append(
            {
                "viewport": name,
                "status": "passed",
                "comment_characters": len(long_comment),
                "unbroken_token_characters": 210,
                "saved_comment_visible": True,
                "comment_editor_cleared": True,
            }
        )
        navigate(page, "Submit ticket", "Short title", mobile)
        expect(page.get_by_label("Short title", exact=True)).to_have_value("")
        expect(page.get_by_label("What happened?", exact=True)).to_have_value("")
        report["form_reset_checks"].append(
            {
                "viewport": name,
                "status": "passed",
                "scenario": "A fresh submission form is empty after the prior ticket was saved",
            }
        )
        if page_errors:
            raise RuntimeError(f"Browser page errors during {name}: {page_errors}")
        report["viewports"].append(
            {
                "name": name,
                "width": width,
                "height": height,
                "journey": "completed",
                "page_errors": page_errors,
            }
        )
    except Exception:
        # Keep the visible failure state without masking the original error.
        try:
            capture(page, directory, f"{name}-failure", report)
        except Exception as capture_error:
            report.setdefault("capture_errors", []).append(str(capture_error))
        raise
    finally:
        context.close()  # Finalizes an optional Playwright video.


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "browser-review-output",
        help="Parent directory; each run writes a new timestamped folder.",
    )
    parser.add_argument("--headed", action="store_true", help="Show Chromium while it runs.")
    parser.add_argument(
        "--record", action="store_true", help="Also record silent WebM browser video."
    )
    args = parser.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        parser.error(
            "Install requirements-browser.txt and run python -m playwright install chromium first."
        )
    directory = args.output.resolve() / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    directory.mkdir(parents=True, exist_ok=False)
    report = {
        "status": "started",
        "data": "isolated fictional demo database",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "playwright": package_version("playwright"),
            "streamlit": package_version("streamlit"),
            "headless": not args.headed,
            "github_commit": os.environ.get("GITHUB_SHA"),
        },
        "captures": [],
        "viewports": [],
        "keyboard_checks": [],
        "long_content_checks": [],
        "form_reset_checks": [],
        "human_visual_review": "not performed by this script",
        "accessibility_scope": "A single keyboard sign-in path; no WCAG or screen-reader claim",
    }
    processes: list[subprocess.Popen] = []
    code = 1
    try:
        with isolated_workspace(processes) as temporary:
            env = os.environ.copy()
            env["SUPPORTDESK_DB"] = str(Path(temporary) / "demo.db")
            # Do not inherit a separately configured model directory.
            env["SUPPORTDESK_ARTIFACTS"] = str(ROOT / "artifacts")
            api_port, ui_port = unused_port(), unused_port()
            while api_port == ui_port:
                ui_port = unused_port()
            env["SUPPORTDESK_API_URL"] = f"http://127.0.0.1:{api_port}"
            ui_url = f"http://127.0.0.1:{ui_port}"
            with (directory / "services.log").open("w", encoding="utf-8") as log:
                api_process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "supportdesk.api:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(api_port),
                    ],
                    cwd=ROOT,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                processes.append(api_process)
                wait_for_service(env["SUPPORTDESK_API_URL"] + "/health", api_process)
                ui_process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "streamlit",
                        "run",
                        "app.py",
                        "--server.address",
                        "127.0.0.1",
                        "--server.port",
                        str(ui_port),
                        "--server.headless",
                        "true",
                        "--browser.gatherUsageStats",
                        "false",
                    ],
                    cwd=ROOT,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                processes.append(ui_process)
                wait_for_service(ui_url + "/_stcore/health", ui_process)
                try:
                    with sync_playwright() as playwright:
                        browser = playwright.chromium.launch(
                            headless=not args.headed,
                            executable_path=os.environ.get("CHROMIUM_PATH"),
                        )
                        report["environment"]["browser"] = "Chromium " + browser.version
                        try:
                            inspect_viewport(
                                browser,
                                ui_url,
                                directory,
                                "desktop",
                                1440,
                                1000,
                                args.record,
                                report,
                            )
                            inspect_viewport(
                                browser, ui_url, directory, "mobile", 390, 844, args.record, report
                            )
                        finally:
                            browser.close()
                finally:
                    stop_services(processes)
        overflow = [item["file"] for item in report["captures"] if item["horizontal_overflow"]]
        report["status"] = "needs_layout_review" if overflow else "browser_checks_completed"
        report["overflow_captures"] = overflow
        code = 1 if overflow else 0
    except (Exception, KeyboardInterrupt) as exc:
        report["status"] = "failed_or_interrupted"
        report["error"] = f"{type(exc).__name__}: {exc}"
        print(report["error"], file=sys.stderr)
    finally:
        stop_services(processes)
        report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        (directory / "review.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
    print(f"Browser review files: {directory}")
    print("Captures are ready for review.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
