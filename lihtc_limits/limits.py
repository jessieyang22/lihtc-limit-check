"""Project-level MTSP income and rent limits.

Rules implemented (sources in README):
- Published MTSP 50% limit for a year = HUD Section 8 VLIL for that area. It CAN fall.
- A non-impacted project's 50% limit is the highest published 50% limit since the
  project's first year (IRC 142(d)(2)(E), HUD FY2026 MTSP briefing p.3-4):
      MTSP_VLIL(project, FY) = max(VLIL(first_fy..FY))
- A HERA "impacted" project (area marked Special, project placed in service on or
  before 12/31/2008) uses the greater of its regular limit and the HERA Special limit.
- Other set-asides scale from the 50% limit: limit(pct) = limit50 * pct / 50
  (60% = 1.2x, matches HUD's published 60% column exactly in all FY19-FY26 rows;
  income-averaging 20-80% per Rev. Rul. 2020-4).
- Max gross rent = floor(30% * income limit at imputed size / 12), imputed size =
  1.5 persons per bedroom, 1 person for an efficiency (IRC 42(g)(2)(C)). Fractional
  sizes interpolate between neighbors (1.5 = average of 1- and 2-person limits).
"""
from dataclasses import dataclass
import math

import pandas as pd

FIRST_FY = 2019
CURRENT_FY = 2026


@dataclass
class Limit:
    value: float          # dollars
    driver_fy: int        # which published year sets it
    source: str           # "regular" or "hera_special"
    table_value: float    # what the current-year published table says (regular)

    @property
    def held_harmless_gap(self) -> float:
        return self.value - self.table_value


def _area_rows(panel: pd.DataFrame, fips: str) -> pd.DataFrame:
    rows = panel[panel["fips"] == str(fips).zfill(10)].set_index("fy").sort_index()
    if rows.empty:
        raise KeyError(f"fips {fips} not in MTSP panel")
    return rows


def income_limit(panel, fips, hh_size, pct=60, first_fy=FIRST_FY, as_of_fy=CURRENT_FY,
                 placed_in_service_year=None) -> Limit:
    """Income limit a project may use for a household of hh_size (1-8)."""
    if not 1 <= hh_size <= 8:
        raise ValueError("hh_size must be 1-8 (HUD publishes 1-8 person limits)")
    rows = _area_rows(panel, fips)
    col = f"l50_{hh_size}"
    start = max(first_fy, FIRST_FY)
    window = rows.loc[start:as_of_fy, col].dropna()
    if window.empty:
        raise KeyError(f"no published limits for {fips} in FY{start}-FY{as_of_fy}")
    best_fy = int(window.idxmax())
    best = float(window.max())
    # ties: report the latest year that achieves the max
    best_fy = int(window[window == best].index.max())
    source = "regular"
    pis = placed_in_service_year if placed_in_service_year is not None else first_fy
    if pis <= 2008 and as_of_fy in rows.index and rows.loc[as_of_fy, "hera_type"] == "Special":
        h = rows.loc[as_of_fy, f"h50_{hh_size}"]
        if pd.notna(h) and float(h) > best:
            best, best_fy, source = float(h), as_of_fy, "hera_special"
    table = float(rows.loc[as_of_fy, col])
    scale = pct / 50.0
    return Limit(value=round(best * scale, 2), driver_fy=best_fy, source=source,
                 table_value=round(table * scale, 2))


IMPUTED_SIZE = {0: 1.0, 1: 1.5, 2: 3.0, 3: 4.5, 4: 6.0, 5: 7.5}


def _limit_at_size(panel, fips, size, **kw):
    lo, hi = math.floor(size), math.ceil(size)
    a = income_limit(panel, fips, lo, **kw)
    if lo == hi:
        return a.value, a.table_value
    b = income_limit(panel, fips, hi, **kw)
    return (a.value + b.value) / 2, (a.table_value + b.table_value) / 2


def rent_limit(panel, fips, bedrooms, pct=60, **kw):
    """Max monthly gross rent (tenant rent + utility allowance) for a unit.
    Returns (project_rent_limit, table_rent_limit)."""
    size = IMPUTED_SIZE[bedrooms]
    proj, table = _limit_at_size(panel, fips, size, pct=pct, **kw)
    return math.floor(proj * 0.30 / 12), math.floor(table * 0.30 / 12)


def check_household(panel, fips, hh_size, annual_income, pct=60, placed_in_service_year=2019,
                    as_of_fy=CURRENT_FY):
    """Eligibility at move-in under the correct project limit vs the naive
    current-year table. Returns a dict a reviewer can read."""
    lim = income_limit(panel, fips, hh_size, pct=pct, first_fy=placed_in_service_year,
                       as_of_fy=as_of_fy, placed_in_service_year=placed_in_service_year)
    correct = annual_income <= lim.value
    naive = annual_income <= lim.table_value
    return {
        "fips": str(fips).zfill(10),
        "hh_size": hh_size,
        "income": annual_income,
        "set_aside_pct": pct,
        "placed_in_service_year": placed_in_service_year,
        "project_limit": lim.value,
        "limit_set_by": f"FY{lim.driver_fy} {lim.source}",
        "fy_table_limit": lim.table_value,
        "eligible": correct,
        "naive_table_says_eligible": naive,
        "flag": ("WRONG_REJECT" if correct and not naive else
                 "WRONG_ACCEPT" if naive and not correct else "OK"),
        "margin": round(lim.value - annual_income, 2),
    }
