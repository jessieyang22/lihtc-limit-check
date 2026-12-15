"""Fails if any headline number in README.md differs from results/summary.json."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fmt(v):
    return f"{v:,}" if isinstance(v, int) else f"{v:g}"


def test_readme_headline_numbers_match_results():
    s = json.loads((ROOT / "results" / "summary.json").read_text())
    readme = (ROOT / "README.md").read_text()
    tagged = re.findall(r"<!--n:(\w+)-->([^<]+)<!--/n-->", readme)
    assert len(tagged) >= 10, "README should tag its headline numbers"
    for key, shown in tagged:
        assert key in s, f"README tags unknown key {key}"
        assert shown.strip() == fmt(s[key]), f"{key}: README shows {shown!r}, results say {fmt(s[key])!r}"
