# Changelog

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
