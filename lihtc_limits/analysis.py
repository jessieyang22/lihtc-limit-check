"""National scan: where does the FY2026 MTSP table understate the limit a
project is entitled to, and how many LIHTC units sit there?

Writes results/area_declines_fy26.csv, results/state_summary.csv,
results/county_impact.csv, results/summary.json.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import lihtc_db
from .panel import load_panel

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
CUR, PREV = 2026, 2025
NEW_ENGLAND = lihtc_db.NEW_ENGLAND
IMPUTED = {0: (1, 1), 1: (1, 2), 2: (3, 3), 3: (4, 5), 4: (6, 6)}  # sizes averaged per bedroom count


def wide(panel, col):
    return panel.pivot_table(index="fips", columns="fy", values=col, aggfunc="first")


def rent(lim_by_size, br, pct):
    a, b = IMPUTED[br]
    inc = (lim_by_size[a] + lim_by_size[b]) / 2 * pct / 50
    return np.floor(inc * 0.30 / 12)


def run():
    RES.mkdir(exist_ok=True)
    panel = load_panel()
    cur = panel[panel.fy == CUR].set_index("fips")
    W = {p: wide(panel, f"l50_{p}") for p in range(1, 9)}

    # ---- 1. area-level declines -------------------------------------------
    dec_any = pd.Series(False, index=W[1].index)
    for p in range(1, 9):
        dec_any |= W[p][CUR] < W[p][PREV]
    chg4 = W[4][CUR] / W[4][PREV] - 1
    areas = cur[["stusps", "county_town_name", "area_name", "hera_type"]].copy()
    areas["l50_4_fy25"] = W[4][PREV]
    areas["l50_4_fy26"] = W[4][CUR]
    areas["pct_change_4p"] = chg4.round(4)
    areas["l60_4_gap_dollars"] = ((W[4][PREV] - W[4][CUR]).clip(lower=0) * 1.2).round(0)
    areas["declined"] = dec_any
    declines = areas[areas.declined].sort_values("pct_change_4p")
    declines.to_csv(RES / "area_declines_fy26.csv")
    max_prior = pd.concat([W[4][y] for y in range(2019, CUR)], axis=1).max(axis=1)
    below_any_prior = int((W[4][CUR] < max_prior).sum())

    st = areas.groupby("stusps").agg(areas=("declined", "size"), declined=("declined", "sum"))
    st["share_declined"] = (st.declined / st.areas).round(3)
    st.sort_values("declined", ascending=False).to_csv(RES / "state_summary.csv")

    # rent gap for a 2BR at 60% in a decline area, project placed in service FY25 or earlier
    sizes_prev = {p: W[p][PREV] for p in range(1, 9)}
    sizes_cur = {p: W[p][CUR] for p in range(1, 9)}
    gap2 = (rent({p: np.maximum(sizes_prev[p], sizes_cur[p]) for p in sizes_prev}, 2, 60)
            - rent(sizes_cur, 2, 60))
    gap2_dec = gap2[dec_any]

    # ---- 2. HERA special ---------------------------------------------------
    sp = cur[cur.hera_type == "Special"]
    hera_gap4 = (sp["h50_4"] - sp["l50_4"]) / sp["l50_4"]

    # ---- 3. LIHTC units in counties where the FY26 table is too low ---------
    lihtc = lihtc_db.load()
    county_rows = cur[cur.index.str.endswith("99999") & ~cur.stusps.isin(NEW_ENGLAND)]
    c5 = county_rows.index.str[:5]
    # entitled 50% limits by first-year vintage v (FY2019..FY2025); pre-2019 => v=2019 (lower bound)
    recs = []
    for v in range(2019, CUR):
        ent = {p: pd.concat([W[p][y] for y in range(v, CUR + 1)], axis=1).max(axis=1) for p in range(1, 9)}
        for pct in (50, 60):
            for br in range(5):
                g = (rent(ent, br, pct) - rent(sizes_cur, br, pct)).reindex(county_rows.index)
                recs.append(pd.DataFrame({"county5": c5, "vintage": v, "pct": pct, "br": br,
                                          "rent_gap": g.values}))
    gaps = pd.concat(recs, ignore_index=True)
    gaps = gaps.pivot_table(index=["county5", "vintage", "pct"], columns="br", values="rent_gap").reset_index()
    gaps.columns = ["county5", "vintage", "pct"] + [f"gap_{b}br" for b in range(5)]

    l = lihtc[~lihtc.stusps.isin(NEW_ENGLAND)].copy()
    l["vintage"] = l.yr_pis.clip(lower=2019)
    l = l[l.yr_pis <= 2025]  # placed in service before the FY26 limits took effect
    m = l.merge(gaps, on=["county5", "vintage", "pct"], how="left")
    unmatched_units = float(m[m.gap_0br.isna()].li_units.sum())
    m = m.dropna(subset=["gap_0br"])
    m["monthly_headroom"] = sum(m[f"li_{b}br"] * m[f"gap_{b}br"] for b in range(5))
    m["affected"] = m[[f"gap_{b}br" for b in range(5)]].max(axis=1) > 0
    aff = m[m.affected]
    unassisted = aff[~aff.assisted.astype(bool)]
    county_imp = (aff.groupby(["stusps", "county5"], as_index=False)
                  .agg(projects=("projects", "sum"), li_units=("li_units", "sum"),
                       monthly_rent_headroom=("monthly_headroom", "sum")))
    county_imp["annual_rent_headroom"] = county_imp.monthly_rent_headroom * 12
    county_imp = county_imp.sort_values("annual_rent_headroom", ascending=False)
    county_imp.round(0).to_csv(RES / "county_impact.csv", index=False)
    recent = aff[aff.yr_pis >= 2019]

    # ---- 4. worked example ---------------------------------------------------
    ex_fips = declines.index[0]
    ex = declines.iloc[0]

    summary = {
        "fy26_areas": int(len(areas)),
        "fy26_areas_declined_vs_fy25": int(dec_any.sum()),
        "fy26_share_declined_pct": round(float(dec_any.mean()) * 100, 1),
        "mtsp_rows_fy19_fy26": int(len(panel)),
        "fy26_areas_below_any_fy19_fy25_peak": below_any_prior,
        "median_decline_pct_4p": round(float(chg4[dec_any].median()) * 100, 2),
        "max_decline_pct_4p": round(float(chg4.min()) * 100, 2),
        "areas_declined_ge_4pct": int((chg4 <= -0.04).sum()),
        "jurisdictions_with_a_decline": int((st.declined > 0).sum()),
        "median_2br_60pct_rent_gap_in_decline_areas": float(gap2_dec.median()),
        "max_2br_60pct_rent_gap": float(gap2_dec.max()),
        "hera_special_areas_fy26": int(len(sp)),
        "hera_special_median_premium_pct_4p": round(float(hera_gap4.median()) * 100, 2),
        "lihtc_projects_affected": int(aff.projects.sum()),
        "lihtc_li_units_affected": int(round(aff.li_units.sum())),
        "lihtc_li_units_affected_pis_2019_2025": int(round(recent.li_units.sum())),
        "lihtc_counties_affected": int(county_imp.county5.nunique()),
        "annual_rent_headroom_dollars": int(round(county_imp.annual_rent_headroom.sum())),
        "lihtc_li_units_affected_no_rental_assistance": int(round(unassisted.li_units.sum())),
        "annual_rent_headroom_no_rental_assistance_dollars": int(round(unassisted.monthly_headroom.sum() * 12)),
        "lihtc_li_units_in_scan": int(round(m.li_units.sum())),
        "share_li_units_affected_pct": round(float(aff.li_units.sum() / m.li_units.sum()) * 100, 1),
        "lihtc_li_units_unmatched_county": int(round(unmatched_units)),
        "example_fips": ex_fips,
        "example_place": f"{ex.county_town_name}, {ex.stusps}",
        "example_l60_4_fy25": int(round(ex.l50_4_fy25 * 1.2)),
        "example_l60_4_fy26": int(round(ex.l50_4_fy26 * 1.2)),
    }
    (RES / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
