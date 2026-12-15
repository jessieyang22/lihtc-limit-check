"""Check one household against the limit its LIHTC/bond project may use.

  python3 -m lihtc_limits.cli --fips 5603399999 --hh 4 --income 63000 --pct 60 --pis 2022
"""
import argparse
import json

from .limits import check_household, rent_limit
from .panel import load_panel


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fips", required=True, help="10-digit HUD fips (county + 99999, or New England town)")
    ap.add_argument("--hh", type=int, required=True, help="household size 1-8")
    ap.add_argument("--income", type=float, required=True, help="annual household income at move-in")
    ap.add_argument("--pct", type=int, default=60, help="set-aside / designated AMI percent (20-80)")
    ap.add_argument("--pis", type=int, default=2019, help="project placed-in-service year (first limits year)")
    ap.add_argument("--bedrooms", type=int, default=None, help="also print max gross rent for this unit size")
    a = ap.parse_args(argv)
    panel = load_panel()
    out = check_household(panel, a.fips, a.hh, a.income, pct=a.pct, placed_in_service_year=a.pis)
    if a.bedrooms is not None:
        proj, table = rent_limit(panel, a.fips, a.bedrooms, pct=a.pct, first_fy=a.pis,
                                 placed_in_service_year=a.pis)
        out["max_gross_rent"] = proj
        out["fy_table_max_gross_rent"] = table
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    main()
