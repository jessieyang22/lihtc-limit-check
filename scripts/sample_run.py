"""Sample run: one household per scenario, written to results/sample_checks.csv.
Income is set halfway between the FY26 table limit and the project's limit when
they differ (the band where the naive table gives the wrong answer), otherwise $500
under the limit."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lihtc_limits.limits import check_household, income_limit  # noqa: E402
from lihtc_limits.panel import load_panel  # noqa: E402

CASES = [
    # fips, hh, pct, placed-in-service year, label
    ("5603399999", 4, 60, 2022, "Sheridan County WY, 2022 project"),
    ("5603399999", 4, 60, 2026, "Sheridan County WY, new FY26 project"),
    ("1203399999", 3, 60, 2020, "Escambia County FL (Pensacola), 2020 project"),
    ("3611399999", 2, 50, 2021, "Warren County NY (Glens Falls), 50% unit"),
    ("4103399999", 1, 60, 2015, "Josephine County OR (named by Oregon OHCS)"),
    ("0402399999", 5, 60, 2005, "Santa Cruz County AZ, pre-2009 HERA project"),
    ("0603799999", 4, 60, 2019, "Los Angeles County CA, no decline"),
]


def main():
    panel = load_panel()
    rows = []
    for fips, hh, pct, pis, label in CASES:
        lim = income_limit(panel, fips, hh, pct=pct, first_fy=pis, placed_in_service_year=pis)
        income = round((lim.value + lim.table_value) / 2) if lim.value > lim.table_value else lim.value - 500
        r = check_household(panel, fips, hh, income, pct=pct, placed_in_service_year=pis)
        r["case"] = label
        rows.append(r)
    df = pd.DataFrame(rows)
    out = Path(__file__).resolve().parents[1] / "results" / "sample_checks.csv"
    df.to_csv(out, index=False)
    print(df[["case", "hh_size", "income", "project_limit", "limit_set_by", "fy_table_limit", "flag"]].to_string(index=False))


if __name__ == "__main__":
    main()
