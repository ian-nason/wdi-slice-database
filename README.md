# World Development Indicators — two-series slice

A small, fully documented slice of the World Bank's **World Development
Indicators** (WDI) as a single queryable DuckDB database: two widely used
series for **all 266 WDI reporting entities** (217 countries/economies + 49
aggregates), full published year range **1960–2025**, as a dense long-format
grid that preserves the null / true-zero distinction.

| Database table | Rows | Contents |
|---|---:|---|
| `entities` | 266 | Every WDI reporting entity, with `is_aggregate`, region, income group |
| `series` | 2 | The two series, with explicit units and World Bank source notes |
| `observations` | 35,112 | Dense entity × year × series grid (266 × 66 × 2); `value` NULL = not reported, 0.0 = true zero |

The two series:

- `SP.DYN.LE00.IN` — Life expectancy at birth, total (**years**)
- `NY.GDP.PCAP.CD` — GDP per capita (**current US$**)

## Scope note: a documented fresh selection

The original datapond WDI slice is unrecoverable and **the exact series it
carried were not recorded**. This is a fresh, scoped selection of two
defensible, widely used WDI series; no reproduction of the original series
choice is claimed.

### Reconciliation to the lost artifact's recorded figures

| Recorded (lost artifact) | This rebuild | Verdict |
|---|---|---|
| 266 entities | 266 entities | **exact match** |
| 49 aggregates | 49 aggregates (48 empty-Region metadata rows + `INX` "Not classified") | **exact match** |
| 13,300 rows | 35,112 observation rows | not comparable: 13,300 most plausibly means one indicator × 266 entities × 50 years (266 × 50 = 13,300), or two series × 25 years in long form; the exact scope was not recorded. This rebuild deliberately takes the **full published range (66 years) for both series, dense**, and documents that choice. |
| 490 nulls | 3,105 nulls | scope-dependent (see above); the null-preservation semantics are identical |
| 5 true zeros | 0 true zeros | neither chosen series contains a reported zero anywhere in 1960–2025; the zero/null distinction is still structurally preserved and gate-checked. The original's five zeros imply at least one different series was in the lost selection. |

## Semantics (deliberate)

- **Dense grid.** One `observations` row exists for every entity × year ×
  series combination. A missing source cell is a row with `value NULL`
  ("not reported"); `0.0` is a true reported zero. Nothing is imputed or
  dropped.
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
2026-12-16"**, retrieved 2026-12-20:

- `https://api.worldbank.org/v2/en/indicator/SP.DYN.LE00.IN?downloadformat=csv`
  — 91,360 bytes, SHA-256 `456a6ec5ffcb62b5365105785db414eb05af02a4fcfdae821ad9ba9bad10472a`
- `https://api.worldbank.org/v2/en/indicator/NY.GDP.PCAP.CD?downloadformat=csv`
  — 147,888 bytes, SHA-256 `124c8e7a67a5b6973a1cc2ae3a5c30e33cdd28863b5ab3332a1e12731ce84e72`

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
```

With the datapond clients: `datapond.connect("wdi-slice")` /
`datapond_connect("wdi-slice")`. Note the hyphen: raw SQL must double-quote
the attached name (`"wdi-slice".observations`).

## Build

```bash
python build_database.py --le-zip data/API_SP.DYN.LE00.IN_DS2_en_csv_v2.zip \
    --gdp-zip data/API_NY.GDP.PCAP.CD_DS2_en_csv_v2.zip \
    --out data/wdi-slice.duckdb --validation-out evidence/validation.json
```

The build hard-fails unless it reproduces: 266 entities, 49 aggregates,
217 countries, 66 years, 35,112 dense observations, identical entity sets and
country metadata across both source zips, and `INX` as the only entity
without a metadata row.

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

This slice is a reorganized redistribution of two series of that dataset; it
is not endorsed by The World Bank.
