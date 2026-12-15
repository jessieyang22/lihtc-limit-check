import math

import pandas as pd
import pytest

from lihtc_limits.limits import check_household, income_limit, rent_limit
from lihtc_limits.panel import load_panel


@pytest.fixture(scope="module")
def panel():
    return load_panel()


def row(panel, fips, fy):
    return panel[(panel.fips == fips) & (panel.fy == fy)].iloc[0]


def test_panel_has_all_years(panel):
    assert sorted(panel.fy.unique()) == list(range(2019, 2027))
    assert (panel.groupby("fy").size() > 4700).all()


def test_60pct_is_exactly_1_2x_50pct(panel):
    for p in range(1, 9):
        assert ((panel[f"l60_{p}"] - panel[f"l50_{p}"] * 1.2).abs() < 0.01).all()


def test_project_limit_never_below_table(panel):
    cur = panel[panel.fy == 2026].sample(300, random_state=0)
    for fips in cur.fips:
        lim = income_limit(panel, fips, 4, pct=60, first_fy=2019)
        assert lim.value >= lim.table_value


def test_sheridan_hold_harmless_uses_fy25(panel):
    r25, r26 = row(panel, "5603399999", 2025), row(panel, "5603399999", 2026)
    lim = income_limit(panel, "5603399999", 4, pct=60, first_fy=2022)
    assert lim.value == r25.l60_4 and lim.table_value == r26.l60_4
    assert lim.driver_fy == 2025


def test_new_project_gets_current_table(panel):
    lim = income_limit(panel, "5603399999", 4, pct=60, first_fy=2026)
    assert lim.value == lim.table_value == row(panel, "5603399999", 2026).l60_4


def test_oregon_declines_match_ohcs_list():
    # Oregon OHCS: "2026 data show a decline in the AMIs for Baker, Josephine, Lake, and Wallowa Counties"
    d = pd.read_csv("results/area_declines_fy26.csv")
    assert set(d[d.stusps == "OR"].county_town_name) == {
        "Baker County", "Josephine County", "Lake County", "Wallowa County"}


def test_hera_special_only_for_pre_2009(panel):
    fips = "0402399999"  # Santa Cruz County AZ, Special in FY26
    r = row(panel, fips, 2026)
    assert r.hera_type == "Special"
    old = income_limit(panel, fips, 5, pct=60, first_fy=2005, placed_in_service_year=2005)
    new = income_limit(panel, fips, 5, pct=60, first_fy=2010, placed_in_service_year=2010)
    assert old.value == r.h60_5 and old.source == "hera_special"
    assert new.source == "regular"


def test_rent_limit_formula(panel):
    fips = "0603799999"
    r = row(panel, fips, 2026)
    proj, table = rent_limit(panel, fips, 0, pct=60, first_fy=2026)
    assert table == math.floor(r.l60_1 * 0.30 / 12)
    proj, table = rent_limit(panel, fips, 1, pct=60, first_fy=2026)
    assert table == math.floor((r.l60_1 + r.l60_2) / 2 * 0.30 / 12)
    proj, table = rent_limit(panel, fips, 3, pct=50, first_fy=2026)
    assert table == math.floor((r.l50_4 + r.l50_5) / 2 * 0.30 / 12)


def test_check_flags_wrong_reject(panel):
    out = check_household(panel, "5603399999", 4, 63000, pct=60, placed_in_service_year=2022)
    assert out["eligible"] and not out["naive_table_says_eligible"]
    assert out["flag"] == "WRONG_REJECT"


def test_bad_household_size(panel):
    with pytest.raises(ValueError):
        income_limit(panel, "5603399999", 9)
