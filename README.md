# World Development Indicators — three-series slice

A small, fully documented slice of the World Bank's **World Development
Indicators** (WDI) as a single queryable DuckDB database: three widely used
series for **all 266 WDI reporting entities** (217 countries/economies + 49
aggregates), full published year range **1960–2025**, as a dense long-format
grid that preserves the null / true-zero distinction.

| Database table | Rows | Contents |
|---|---:|---|
| `entities` | 266 | Every WDI reporting entity, with `is_aggregate`, region, income group |
| `series` | 3 | The three series, with explicit units and World Bank source notes |
| `observations` | 52,668 | Dense entity × year × series grid (266 × 66 × 3); `value` NULL = not reported, 0.0 = true zero |
| `original_scope_2000_2024` | 13,300 | **View** (adds no rows): GDP per capita + GDP growth, 2000–2024 — the dataset's original two-series scope |

The three series:

- `SP.DYN.LE00.IN` — Life expectancy at birth, total (**years**)
- `NY.GDP.PCAP.CD` — GDP per capita (**current US$**)
- `NY.GDP.MKTP.KD.ZG` — GDP growth (**annual %**)

## The `original_scope_2000_2024` view

The original datapond WDI slice (before the 2026-12-20 rebuild) carried
exactly two series — `NY.GDP.PCAP.CD` and `NY.GDP.MKTP.KD.ZG` — for
2000–2024 (266 × 2 × 25 = 13,300 dense rows). That scope was recovered from
the original build's handoff after the rebuild had already shipped
`SP.DYN.LE00.IN` + `NY.GDP.PCAP.CD` over 1960–2025. This release keeps the
rebuild's full coverage unchanged, adds `NY.GDP.MKTP.KD.ZG`, and exposes the
original scope as the view `original_scope_2000_2024` (same columns as
`observations`). The view reflects **this artifact's WDI edition
(2026-12-16)**, not the original artifact's earlier edition: against the
original's recorded, edition-dated figures (13,300 rows; 490 explicit nulls;
5 true zeros at API `lastupdated` 2026-11-11), the view reproduces 13,300
rows and 490 nulls exactly (208 in `NY.GDP.PCAP.CD`, 282 in
`NY.GDP.MKTP.KD.ZG`) and carries 6 true zeros, one more than recorded — an
edition revision (the recorded five were not itemized; the six here are ASM
2011, DEU 2024, NRU 2005/2010/2022 and TUV 2023, all in GDP growth).

## Semantics (deliberate)

- **Dense grid.** One `observations` row exists for every entity × year ×
  series combination. A missing source cell is a row with `value NULL`
  ("not reported"); `0.0` is a true reported zero. Nothing is imputed or
  dropped. The only reported zeros anywhere in 1960–2025 are in
  `NY.GDP.MKTP.KD.ZG` (zero growth years, e.g. Nauru); the other two series
  contain none. The zero/null distinction is gate-checked.
- **Aggregates are distinguishable.** `entities.is_aggregate` is `true` for
  the 48 World Bank groupings whose `Region` is empty in the source country
  metadata (World, income groups, regional aggregates, …) and for `INX`
  ("Not classified"), the residual bucket that ships with no metadata row.
  Filter `NOT is_aggregate` for country-level analysis; mixing the two
  double-counts.
- **`wb_code` is the World Bank 3-letter code, not guaranteed ISO 3166-1
  alpha-3.** It coincides with ISO alpha-3 for most economies, but e.g.
  Kosovo is `XKX` and Channel Islands is `CHI` (both WB-specific), and
  aggregate codes (`WLD`, `EUU`, `ARB`, …) are not ISO codes. No ISO mapping
  is invented; none is lost, since the source publishes none here.

## Source edition (pinned)

World Bank bulk-download CSV zips, WDI edition **"Last Updated Date:
2026-12-16"** in all three files (retrieved 2026-12-20; `NY.GDP.MKTP.KD.ZG`
retrieved 2026-12-21, same edition):

- `https://api.worldbank.org/v2/en/indicator/SP.DYN.LE00.IN?downloadformat=csv`
  — 91,360 bytes, SHA-256 `456a6ec5ffcb62b5365105785db414eb05af02a4fcfdae821ad9ba9bad10472a`
- `https://api.worldbank.org/v2/en/indicator/NY.GDP.PCAP.CD?downloadformat=csv`
  — 147,888 bytes, SHA-256 `124c8e7a67a5b6973a1cc2ae3a5c30e33cdd28863b5ab3332a1e12731ce84e72`
- `https://api.worldbank.org/v2/en/indicator/NY.GDP.MKTP.KD.ZG?downloadformat=csv`
  — 140,959 bytes, SHA-256 `bb44debf30be3006cd9850e2c5068f16e5ae37cc9ef7344606cfcb7fead0d52f`

The World Bank regenerates these bulk files as WDI updates land; the build
pins the exact bytes and refuses a silently changed edition (re-pin
deliberately to refresh). Per-member SHA-256 values are in
`evidence/source-manifest.json`.

## Quick start

```sql
INSTALL httpfs; LOAD httpfs;
ATTACH '<attach_url>' AS wdi (READ_ONLY);
-- Life expectancy vs GDP per capita, countries only, 2023
SELECT e.entity_name,
       max(value) FILTER (series_code = 'SP.DYN.LE00.IN') AS life_exp,
       max(value) FILTER (series_code = 'NY.GDP.PCAP.CD') AS gdp_pc
FROM wdi.observations o JOIN wdi.entities e USING (wb_code)
WHERE year = 2023 AND NOT e.is_aggregate
GROUP BY e.entity_name ORDER BY gdp_pc DESC NULLS LAST LIMIT 10;
-- The original two-series 2000-2024 scope, via the view
SELECT e.entity_name, o.year,
       max(value) FILTER (series_code = 'NY.GDP.PCAP.CD') AS gdp_pc,
       max(value) FILTER (series_code = 'NY.GDP.MKTP.KD.ZG') AS gdp_growth
FROM wdi.original_scope_2000_2024 o JOIN wdi.entities e USING (wb_code)
WHERE e.wb_code = 'TGO' AND o.year BETWEEN 2020 AND 2024
GROUP BY 1, 2 ORDER BY 2;
```

With the datapond clients: `datapond.connect("wdi-slice")` /
`datapond_connect("wdi-slice")`. Note the hyphen: raw SQL must double-quote
the attached name (`"wdi-slice".observations`).

## Build

```bash
python build_database.py --le-zip data/API_SP.DYN.LE00.IN_DS2_en_csv_v2.zip \
    --gdp-zip data/API_NY.GDP.PCAP.CD_DS2_en_csv_v2.zip \
    --growth-zip data/API_NY.GDP.MKTP.KD.ZG_DS2_en_csv_v2.zip \
    --out data/wdi-slice.duckdb --validation-out evidence/validation.json
```

The build hard-fails unless it reproduces: 266 entities, 49 aggregates,
217 countries, 66 years, 52,668 dense observations, 13,300 rows in the
`original_scope_2000_2024` view, identical entity sets across all three
source zips, identical country metadata between the two 2026-12-20 zips
(the `NY.GDP.MKTP.KD.ZG` zip must agree on every classification field and
may only *extend* `special_notes` — it appends national-accounts text for
SOM and SYR; the `entities` table retains the two earlier zips' text
unchanged), and `INX` as the only entity without a metadata row.

## License and attribution

World Development Indicators data are © The World Bank, licensed **CC BY 4.0**
(https://creativecommons.org/licenses/by/4.0/), which permits copying,
redistribution and adaptation with attribution. Terms recorded from the World
Bank "Terms of Use for Datasets" page
(https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets) and the
data catalog license listing
(https://datacatalog.worldbank.org/public-licenses), checked 2026-12-20.

Required attribution:

> World Development Indicators, The World Bank. License: CC BY 4.0.

This slice is a reorganized redistribution of three series of that dataset; it
is not endorsed by The World Bank.
