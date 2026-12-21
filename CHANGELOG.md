# Changelog

## 2026-12-21 — add GDP growth + the original-scope view (wdi-slice-2)

- The original (pre-rebuild) slice's exact scope was recovered from its
  handoff: NY.GDP.PCAP.CD + NY.GDP.MKTP.KD.ZG, 2000–2024, 13,300 dense rows.
- Added `NY.GDP.MKTP.KD.ZG` (GDP growth, annual %) on the same dense grid,
  same WDI edition (2026-12-16; zip retrieved 2026-12-21). `observations` is
  now 52,668 rows (266 × 66 × 3); `series` has 3 rows.
- Added the view `original_scope_2000_2024` (13,300 rows) exposing the
  original two-series 2000–2024 scope. Against the original's edition-dated
  controls: rows and explicit nulls (490 = 208 + 282) match exactly; true
  zeros are 6 vs the recorded 5 (an edition revision; itemized in
  `evidence/lost-artifact-reconciliation.json`).
- All previously published rows preserved exactly (set-difference against the
  prior revision: 0 differing rows in `observations`/`entities`/`series`).

## 2026-12-20 — fresh rebuild (wdi-slice-rebuild-1)

- Fresh implementation and a documented fresh scope: the original slice is
  unrecoverable and its exact two series were not recorded. Chosen series:
  SP.DYN.LE00.IN (life expectancy at birth, total) and NY.GDP.PCAP.CD
  (GDP per capita, current US$).
- Source: World Bank bulk CSV zips, WDI edition 2026-12-16, pinned by SHA-256.
- Tables: `entities` (266; 49 aggregates flagged, incl. INX), `series` (2),
  `observations` (35,112 dense rows, 1960–2025; NULL = not reported,
  0.0 = true zero), plus `_metadata`/`_columns`.
- Reconciliation to recorded figures: 266 entities and 49 aggregates match
  exactly; row/null/zero counts are scope-dependent and documented in
  README.md and evidence/lost-artifact-reconciliation.json.
