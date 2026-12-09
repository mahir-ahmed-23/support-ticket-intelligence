# Real-browser review and screenshot checklist

## Execution status

**Completed on 9 December 2026 in GitHub Actions.** The [successful workflow run](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/runs/48252655779) tested commit `ba186e506e60ce1c18e5ed9b3e30be24b71d9507`. The browser job ran on Ubuntu with Python 3.12.16, Streamlit 1.68.0, Playwright 1.62.0 and headless Chromium 151.0.7922.34.

Both 1440 × 1000 desktop and 390 × 844 narrow journeys completed. The script captured 18 genuine application images, reported no page errors or horizontal overflow, and verified keyboard login (Tab from username to password, then Enter), a visibly saved comment with a cleared editor, and an empty form when starting another ticket. The [unchanged JSON result](BROWSER_REVIEW_RESULT.json) records the exact environment, commit, checks and capture names.

All nine desktop and all nine narrow captures were inspected directly during the AI-assisted release review. No material visual defect was found in those captured regions: headings and primary actions were visible, cards and controls fit, charts and rendered tables were readable, and long comment text wrapped. The [selected screenshot gallery](SCREENSHOTS.md) preserves original PNGs. Some captures show a scrolled portion of a page; this is not proof that every possible screen state has been inspected.

Earlier local browser attempts were blocked by that environment. The completed evidence above comes from the normal GitHub-hosted runner. Full keyboard navigation, screen-reader behaviour, 200% zoom, other browser engines and physical devices remain unverified. Neither the automated checks nor the visual inspection establishes full accessibility conformance.

## Run the optional check on a normal local computer

Use the same Python environment as the README setup. Install the optional browser dependency and Chromium once:

```bash
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python scripts/browser_review.py
```

If the environment is not activated, replace `python` with `.venv/bin/python` on macOS/Linux, or `.\.venv\Scripts\python.exe` in Windows PowerShell. Browser installation needs an internet connection and downloads an additional free browser. It is not required to use Support Desk normally.

The helper starts the API and interface on temporary localhost ports with a new temporary fictional database. It does not use or modify your working ticket database. It then checks desktop (1440 × 1000) and narrow (390 × 844) browser viewports and records genuine captures of the login, queue, details, history, Insights, Model Lab, submission form, created ticket and saved long comment. It waits for loaded content and Model Lab data-grid canvases before capture. After posting a comment it checks the saved conversation text and empty editor; it then starts another ticket and checks that the new form is empty. The narrow viewport is a responsive-layout check, not physical-phone testing.

The default output is a timestamped folder under `browser-review-output/`, containing PNGs, a service log and `review.json`. Existing capture folders are not overwritten. The browser and both services are stopped when the script exits. If a check fails, inspect the log and JSON report; captures produced before failure are partial evidence only.

Optional commands:

```bash
python scripts/browser_review.py --headed
python scripts/browser_review.py --record
```

The recording option produces silent Playwright WebM video when supported by the installed browser package. It is an automated journey, not a narrated portfolio presentation. Do not claim a successful run just because the script exists or starts. A `browser_checks_completed` report means the automated journey and simple overflow checks completed; the visual and accessibility checks below remain separate. The JSON field `human_visual_review` describes what the script itself does; the direct inspection of this release is recorded above.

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

## Maintain GitHub images after review

Choose a few readable images that show actual application behaviour and contain only the fictional scenario. Place those selected images in `docs/images/` and link them from the README. Keep the synthetic-data context visible. Do not replace missing screenshots with generated mockups or label an illustration as a screenshot. Keep full logs, temporary databases and unreviewed browser output out of the repository.

Record the date, operating system, Python/browser versions, viewport sizes, checks performed, findings and fixes in the validation report. The completed record above applies to the specified commit and viewports. Repeat the relevant checks and refresh evidence after changes that affect behaviour or presentation.
