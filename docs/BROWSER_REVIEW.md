# Real-browser review and screenshot checklist

## Execution status

**Not completed in the build environment.** The optional helper has been syntax-checked and its command-line help has been checked. Its browser journeys and screenshot output have not been verified here. Existing Streamlit AppTest scenarios are functional application tests; they do not establish visual quality, keyboard accessibility or mobile usability.

The available local Chromium binary exited before it could open a page because the execution environment denied required socket operations. A separate cloud browser could not reach the local service and its page policy prevented further observation. No workaround was attempted after that policy denial. No application screenshots or recording are claimed in this release.

## Run the optional check on a normal local computer

Use the same Python environment as the README setup. Install the optional browser dependency and Chromium once:

```bash
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python scripts/browser_review.py
```

If the environment is not activated, replace `python` with `.venv/bin/python` on macOS/Linux, or `.\.venv\Scripts\python.exe` in Windows PowerShell. Browser installation needs an internet connection and downloads an additional free browser. It is not required to use Support Desk normally.

The helper starts the API and interface on temporary localhost ports with a new temporary fictional database. It does not use or modify your working ticket database. It then checks desktop (1440 × 1000) and narrow (390 × 844) browser viewports and records genuine captures of the login, queue, details, history, Insights, Model Lab, submission form and created ticket. The narrow viewport is a responsive-layout check, not physical-phone testing.

The default output is a timestamped folder under `browser-review-output/`, containing PNGs, a service log and `review.json`. Existing capture folders are not overwritten. The browser and both services are stopped when the script exits. If a check fails, inspect the log and JSON report; captures produced before failure are partial evidence only.

Optional commands:

```bash
python scripts/browser_review.py --headed
python scripts/browser_review.py --record
```

The recording option produces silent Playwright WebM video when supported by the installed browser package. It is an automated journey, not a narrated portfolio presentation. Do not claim a successful run just because the script exists or starts. A `browser_checks_completed` report means the automated journey and simple overflow checks completed; human review below remains necessary.

## Review each genuine capture

| Check | Desktop and narrow-screen acceptance |
| --- | --- |
| Text | Titles, counts, labels and error messages are readable; important text is not clipped or hidden |
| Navigation | Sidebar can be opened/closed, current page is apparent, and primary actions remain reachable |
| Layout | Cards and controls fit the viewport; no unintended horizontal page scroll; data tables may scroll within their own frame |
| Workflow | A user can sign in, open a ticket, submit a fictional issue and see the result |
| Information | Synthetic-data labels, human-review status and metric denominators remain visible and understandable |
| Charts | Axes and labels are legible; colours are distinguishable; chart content does not overlap adjacent cards |
| Long content | Try a long title, description and comment; wrapping must preserve access to controls |
| Failure feedback | Invalid input and stale changes are understandable; failed drafts remain available |

The script's horizontal-overflow check is a useful signal, not a complete layout audit. View full pages and scroll the main content manually; Streamlit uses internal scroll regions, so a PNG may show only the visible portion of a long page.

## Keyboard and accessibility checks

With the app running normally, use Tab and Shift+Tab to navigate without a mouse. Confirm that focus is visible and follows a sensible order; Enter/Space activate buttons and choices; form controls have useful names; errors remain understandable; and the collapsed sidebar is keyboard-accessible. Check at 200% browser zoom. Use a screen reader if available. This checklist is not a claim of WCAG conformance.

## Prepare GitHub images after review

Choose a few readable images that show actual application behaviour and contain only the fictional scenario. Place those selected images in `docs/images/` and link them from the README. Keep the synthetic-data context visible. Do not replace missing screenshots with generated mockups or label an illustration as a screenshot. Keep full logs, temporary databases and unreviewed browser output out of the repository.

Record the date, operating system, Python/browser versions, viewport sizes, checks performed, findings and fixes in the validation report. Until this is done, visual review remains an explicit release limitation.
