# Chromium checks

With the [Python environment](QUICKSTART.md) active, run the following commands.

```bash
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python scripts/browser_review.py
```

The script starts both services on temporary ports with a separate fictional database. Chromium visits nine views at 1440 × 1000 and 390 × 844. It checks keyboard login, submission, saved comments, cleared forms, page errors and horizontal overflow.

Each run stores screenshots, a service log and `review.json` in `browser-review-output/`. Use `--headed` to watch the run or `--record` to capture video. The narrow viewport tests layout only. Physical devices, screen readers and other browser engines need separate checks.

[Recorded results](BROWSER_REVIEW_RESULT.json) · [Screenshots](SCREENSHOTS.md)
