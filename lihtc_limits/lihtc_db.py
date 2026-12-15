"""Aggregate HUD's public LIHTC property database (LIHTCPUB, 1987-2024 update,
April 2026) to county x placed-in-service-year x ceiling, with bedroom counts.
Only aggregates are written to data/derived; no property names or addresses."""
from pathlib import Path

import numpy as np
import pandas as pd

from .xlsx import read_xlsx

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "lihtcpub" / "LIHTCPUB.xlsx"
OUT = ROOT / "data" / "derived" / "lihtc_county_vintage.csv"
NEW_ENGLAND = {"CT", "ME", "MA", "NH", "RI", "VT"}  # MTSP limits are by town there


def _county5(x):
    """County FIPS from the 2020 tract ID, falling back to the 2010 tract ID.
    HUD writes 'X' where the county is missing (about 11k of 55k 2020 IDs)."""
    out = pd.Series(pd.NA, index=x.index, dtype="object")
    for col in ("fips2020", "fips2010"):
        c = x[col].fillna("").str[:5]
        ok = c.str.fullmatch(r"\d{5}") & out.isna()
        out[ok] = c[ok]
    return out


def build():
    x = read_xlsx(RAW, dtype=str)
    num = lambda c: pd.to_numeric(x[c], errors="coerce")
    df = pd.DataFrame({
        "stusps": x["proj_st"],
        "county5": _county5(x),
        "yr_pis": num("yr_pis"),
        "n_units": num("n_units"),
        "li_units": num("li_units"),
        "inc_ceil": num("inc_ceil"),
        # 1/2/3 = federal and/or state project-based rental assistance
        "assisted": num("rentassist").isin([1, 2, 3]),
    })
    for b in range(5):
        df[f"n_{b}br"] = num(f"n_{b}br")
    df["county_ok"] = df["county5"].notna()
    df["pis_ok"] = df["yr_pis"].between(1987, 2026)
    df["li_units"] = df["li_units"].fillna(0)
    # bedroom mix scaled to low-income units; if mix missing, all LI units counted as 2BR
    br = df[[f"n_{b}br" for b in range(5)]].fillna(0)
    tot = br.sum(axis=1)
    share = br.div(tot.where(tot > 0), axis=0)
    for b in range(5):
        df[f"li_{b}br"] = np.where(tot > 0, share[f"n_{b}br"] * df["li_units"], 0.0)
    df.loc[tot == 0, "li_2br"] = df.loc[tot == 0, "li_units"]
    df["mix_imputed"] = (tot == 0) & (df["li_units"] > 0)
    # ceiling: 1 = 50% AMGI; everything else (60%, income averaging, not reported) priced at 60%
    df["pct"] = np.where(df["inc_ceil"] == 1, 50, 60)
    df["projects"] = 1
    keep = df[df.county_ok & df.pis_ok & (df.li_units > 0)]
    agg = (keep.groupby(["stusps", "county5", "yr_pis", "pct", "assisted"], as_index=False)
           [["projects", "li_units", "li_0br", "li_1br", "li_2br", "li_3br", "li_4br", "mix_imputed"]].sum())
    agg["yr_pis"] = agg["yr_pis"].astype(int)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    agg.to_csv(OUT, index=False)
    stats = {
        "lihtc_records": int(len(df)),
        "records_with_county_pis_and_li_units": int(len(keep)),
        "li_units_total_kept": int(keep.li_units.sum()),
        "records_mix_imputed": int(keep.mix_imputed.sum()),
    }
    return agg, stats


def load():
    if not OUT.exists():
        return build()[0]
    return pd.read_csv(OUT, dtype={"county5": str})


if __name__ == "__main__":
    a, s = build()
    print(s)
