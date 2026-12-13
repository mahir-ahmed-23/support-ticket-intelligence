"""Show the three mutually exclusive outcomes in the held-out evaluation."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "images" / "triage.svg"


def render():
    with (ROOT / "artifacts" / "test_predictions.csv").open(encoding="utf8", newline="") as file:
        issues = list(csv.DictReader(file))
    suggestions = [row for row in issues if row["suggested"] == "True"]
    matched = sum(row["actual"] == row["predicted"] for row in suggestions)
    counts = (matched, len(suggestions) - matched, len(issues) - len(suggestions))
    labels = ("Matched category", "Wrong category", "No suggestion")
    colours = ("#08756e", "#b44827", "#496783")

    x = 36
    sections = []
    for i, (count, label, colour) in enumerate(zip(counts, labels, colours, strict=True)):
        width = 888 * count / len(issues)
        column = 36 + 307 * i
        sections.append(
            f'    <rect x="{x:.2f}" y="85" width="{width:.2f}" height="38" fill="{colour}"/>\n'
            f'    <g transform="translate({column} 0)">\n'
            f'      <rect y="159" width="15" height="15" rx="2" fill="{colour}"/>\n'
            f'      <text x="26" y="175" font-size="22">{label}</text>\n'
            f'      <text y="224" font-weight="bold" font-size="40">{count:,}</text>\n'
            f'    </g>'
        )
        x += width
    bars = "\n".join(sections)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 260" width="960" height="260" role="img" aria-labelledby="title desc">
  <title id="title">How the review rule handled {len(issues):,} Mozilla issues</title>
  <desc id="desc">{counts[0]} matched their recorded category, {counts[1]} differed and {counts[2]} received no suggestion.</desc>
  <rect width="960" height="260" rx="16" fill="#f4f8fa"/>
  <g font-family="Arial, Helvetica, sans-serif" fill="#16344a">
    <text x="34" y="51" font-size="29" font-weight="bold">Category suggestions</text>
    <text x="924" y="49" font-size="22" text-anchor="end">{len(issues):,} Mozilla issues · 2024</text>
{bars}
  </g>
</svg>
"""


if __name__ == "__main__":
    OUTPUT.write_text(render(), encoding="utf8", newline="\n")
