# lihtc-limit-check

Which income and rent limit does a tax credit property actually get to use this year? HUD's FY2026 table is the wrong answer for a lot of existing properties, because the table went down in many places and existing projects are held harmless.

This repo rebuilds the project-level rule from HUD's published data (FY2019 to FY2026), checks a household against it, and measures how many LIHTC units sit in places where reading the current table directly gives the wrong limit.

## Who this is for

[Tire Swing](https://gettireswing.com) (YC Fall 2026, New York) builds AI-assisted compliance for affordable housing. Its product collects tenant documents, extracts income and assets, checks files against program rules (LIHTC, HOME, project-based Section 8, HCV), and flags problems for staff to approve ([company site](https://gettireswing.com), [YC profile](https://www.ycombinator.com/companies/tire-swing)). The limit a file is checked against is the first input to every LIHTC tenant income certification, so this is one rule-layer such a checker needs. Nothing here uses or tests Tire Swing's product.

## The rule

- HUD publishes MTSP (Multifamily Tax Subsidy Project) limits each year. The 50% limit equals the Section 8 very low-income limit, and HUD stopped holding that limit harmless in FY2010, so it can fall ([HUD FY2026 MTSP briefing](https://www.huduser.gov/portal/datasets/mtsp/mtsp26/MTSP-Briefing-26.pdf), pages 1 to 4).
- A project cannot see its limit fall. "Each MTSP's income limit will be the highest Section 8 income limit achieved during the project's qualifying period ... they will need to be done on a project-by-project basis" (same briefing, page 4, implementing IRC 142(d)(2)(E)).
- Projects placed in service on or before 12/31/2008 in areas HUD marks "Special" use the higher HERA Special limit (briefing page 4).
- 60% = 1.2 times the 50% limit, and other income-averaging levels scale the same way (Rev. Rul. 2020-4). This holds exactly in every one of the <!--n:mtsp_rows_fy19_fy26-->38,120<!--/n--> published FY2019 to FY2026 rows (tested).
- Max gross rent = 30% of the income limit for 1.5 persons per bedroom (1 person for a studio), divided by 12 and rounded down (IRC 42(g)(2)(C)).

Oregon's housing agency states the same rule in plain words for 2026: four counties (Baker, Josephine, Lake, and Wallowa) declined, and properties there placed in service between January 1, 2009 and May 31, 2026 "may continue to use the higher 2025 MTSP income and rent limits" ([OHCS](https://www.oregon.gov/ohcs/compliance-monitoring/pages/rent-income-limits.aspx)). The scan below finds exactly those four Oregon counties and no others, which is one of the tests.

## Results

All numbers below are written by the code to `results/summary.json` and checked against this file by `tests/test_readme_numbers.py`.

**The FY2026 table fell in about one in six areas.**
- <!--n:fy26_areas_declined_vs_fy25-->803<!--/n--> of <!--n:fy26_areas-->4,764<!--/n--> HUD areas (counties, plus New England towns) have a lower FY2026 limit than FY2025. That is <!--n:fy26_share_declined_pct-->16.2<!--/n-->% of areas.
- <!--n:fy26_areas_below_any_fy19_fy25_peak-->818<!--/n--> areas are below their FY2019 to FY2025 peak, so a project placed in service in any of those years is owed a higher limit than the table shows.
- Median change in the declining areas, 4-person limit: <!--n:median_decline_pct_4p-->-1.92<!--/n-->%. The largest drop is <!--n:max_decline_pct_4p-->-5<!--/n-->% (HUD caps annual decreases at 5%), and <!--n:areas_declined_ge_4pct-->175<!--/n--> areas fell by 4% or more.
- <!--n:jurisdictions_with_a_decline-->53<!--/n--> of 56 states and territories have at least one declining area (all but DC, Delaware, and Hawaii). By count, Vermont (103 towns), Indiana (59 counties), and Maine and Texas (40 each) lead. See `results/state_summary.csv`.

**What a wrong limit costs.**
- For a 2-bedroom unit at 60% in a declining area, the held-harmless max rent is a median $<!--n:median_2br_60pct_rent_gap_in_decline_areas-->25<!--/n--> a month above the FY2026 table rent, and up to $<!--n:max_2br_60pct_rent_gap-->116<!--/n-->.
- Example: Sheridan County, WY. FY2025 60% limit for 4 people was $<!--n:example_l60_4_fy25-->64,800<!--/n-->, FY2026 table says $<!--n:example_l60_4_fy26-->61,560<!--/n-->. A 4-person household earning $63,180 at a project placed in service in 2022 is eligible, but a check against the FY2026 table rejects it. `results/sample_checks.csv` shows this and six other cases, including a pre-2009 HERA project and a new FY2026 project that correctly gets the lower table.

**How many LIHTC units are in those places.** Joining HUD's public LIHTC property database (projects placed in service through 2025, outside New England) to the county limits:
- <!--n:lihtc_li_units_affected-->360,129<!--/n--> low-income units in <!--n:lihtc_projects_affected-->6,839<!--/n--> projects across <!--n:lihtc_counties_affected-->481<!--/n--> counties are owed a higher limit than the FY2026 table shows. That is <!--n:share_li_units_affected_pct-->11.7<!--/n-->% of the <!--n:lihtc_li_units_in_scan-->3,076,326<!--/n--> low-income units scanned. <!--n:lihtc_li_units_affected_pis_2019_2025-->63,646<!--/n--> of them are in projects placed in service from 2019 on.
- Rent ceiling given up if every one of those units were priced off the FY2026 table instead of its held-harmless limit: $<!--n:annual_rent_headroom_dollars-->86,880,123<!--/n--> a year. Leaving out projects with project-based rental assistance (whose rents are set by a contract, not the LIHTC ceiling): <!--n:lihtc_li_units_affected_no_rental_assistance-->303,003<!--/n--> units and $<!--n:annual_rent_headroom_no_rental_assistance_dollars-->73,115,732<!--/n--> a year. This is a ceiling on headroom, not money owners are losing, because many LIHTC rents sit below the max for market reasons. Basis: per-county rent gap for each bedroom size, times that project's low-income units by bedroom, at 50% for projects that elected 50% and 60% for everything else. County list: `results/county_impact.csv`.

**HERA Special.** <!--n:hera_special_areas_fy26-->2,277<!--/n--> FY2026 areas carry a HERA Special limit. Its median premium over the regular 4-person limit is <!--n:hera_special_median_premium_pct_4p-->4.21<!--/n-->%, which only pre-2009 projects get.

## How it plugs in

A certification checker needs three inputs for the limit, not one: the area, the project's placed-in-service year (or first year of its qualifying period), and whether it is a HERA impacted project. With those, `check_household` returns the limit, which published year set it, and a flag:
- `WRONG_REJECT`: eligible under the project's held-harmless limit, rejected by the current table.
- `WRONG_ACCEPT`: reserved for the reverse case (for example, a project placed in service after the FY2026 effective date applying last year's higher table).

## How to run

```
pip install -r requirements.txt
bash scripts/fetch_data.sh                 # HUD MTSP FY19-FY26 + LIHTC database (public, about 30 MB zipped)
python3 -m lihtc_limits.panel              # data/derived/mtsp_panel_fy19_fy26.csv.gz
python3 -m lihtc_limits.lihtc_db           # data/derived/lihtc_county_vintage.csv (county aggregates only)
python3 -m lihtc_limits.analysis           # results/*.csv, results/summary.json
python3 scripts/sample_run.py              # results/sample_checks.csv
python3 -m pytest -q                       # tests, including README-number check

# one household
python3 -m lihtc_limits.cli --fips 5603399999 --hh 4 --income 63000 --pct 60 --pis 2022 --bedrooms 2
```

The derived panel and county aggregates are committed, so the tests and CLI run without the raw download.

## Limits

- History starts at FY2019. A project placed in service before 2019 may be owed an even higher limit from an earlier peak, so its gap here is a lower bound.
- Placed-in-service year is used as the project's first limit year. HUD's database does not give the exact date, and the fiscal-year boundary (HUD limits take effect in spring) is not modeled.
- New England (MTSP limits by town) and units without a county code (412 units) are left out of the unit counts, but New England towns are in the area counts.
- The LIHTC database covers projects reported through the 2024 update, so 2025 placements are mostly missing. Bedroom mix is missing for some projects, and those units are counted as 2-bedroom.
- Income-averaging projects and projects with no reported ceiling are priced at 60%.
- State agencies can add stricter rules (for example, using a different effective date). This only implements the federal floor.
- Not legal or tax advice.

## Data

All inputs are U.S. government works from HUD USER, public domain: [MTSP income limits FY2019 to FY2026](https://www.huduser.gov/portal/datasets/mtsp.html) and the [LIHTC property database](https://www.huduser.gov/portal/datasets/lihtc/property.html) (1987 to 2024, April 2026 release). Two HUD files ship with XML defects that openpyxl rejects. `lihtc_limits/xlsx.py` repairs them in memory without touching cell data.

Code: MIT license.
