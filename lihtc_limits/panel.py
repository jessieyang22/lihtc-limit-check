"""Build one long panel of HUD MTSP income limits, FY2019-FY2026.

Each HUD file has a slightly different schema (FY19-22 key on fips2010 and
cbsasub, FY23+ key on fips and hud_area_code). This normalizes them to:

fy, fips, stusps, county_town_name, area_code, area_name, median,
l50_1..l50_8, l60_1..l60_8, hera_type, h50_1..h50_8, h60_1..h60_8
"""
from pathlib import Path

import pandas as pd

from .xlsx import read_xlsx

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DERIVED = ROOT / "data" / "derived"
YEARS = list(range(2019, 2027))


def load_year(fy: int) -> pd.DataFrame:
    yy = fy % 100
    df = read_xlsx(RAW / f"MTSP-Data-FY{yy}.xlsx")
    df.columns = [c.lower() for c in df.columns]
    out = pd.DataFrame()
    out["fips"] = (df["fips"] if "fips" in df else df["fips2010"]).astype("int64").astype(str).str.zfill(10)
    out["stusps"] = df["stusps"]
    out["county_town_name"] = df["county_town_name"]
    out["area_code"] = df["hud_area_code"] if "hud_area_code" in df else df["cbsasub"]
    out["area_name"] = df["hud_area_name"] if "hud_area_name" in df else df["areaname"]
    out["median"] = df[f"median{fy}"]
    for p in range(1, 9):
        out[f"l50_{p}"] = df[f"lim50_{yy}p{p}"]
        out[f"l60_{p}"] = df[f"lim60_{yy}p{p}"]
        out[f"h50_{p}"] = df[f"lim50_hera_{yy}p{p}"]
        out[f"h60_{p}"] = df[f"lim60_hera_{yy}p{p}"]
    out["hera_type"] = df[f"hera_lim_type{yy}"]
    out.insert(0, "fy", fy)
    return out


def build_panel() -> pd.DataFrame:
    panel = pd.concat([load_year(fy) for fy in YEARS], ignore_index=True)
    DERIVED.mkdir(parents=True, exist_ok=True)
    panel.to_csv(DERIVED / "mtsp_panel_fy19_fy26.csv.gz", index=False)
    return panel


def load_panel() -> pd.DataFrame:
    path = DERIVED / "mtsp_panel_fy19_fy26.csv.gz"
    if not path.exists():
        return build_panel()
    return pd.read_csv(path, dtype={"fips": str})


if __name__ == "__main__":
    p = build_panel()
    print(p.groupby("fy").size())
