# World Development Indicators three-series slice Data Dictionary

Three data tables (entities, series, observations) and one view.

`original_scope_2000_2024` is a VIEW over `observations` (it adds no
rows): GDP per capita (NY.GDP.PCAP.CD) + GDP growth
(NY.GDP.MKTP.KD.ZG), 2000-2024 -- the exact scope of the original
datapond WDI slice (266 x 2 x 25 = 13,300 rows), at this artifact's
WDI edition. It is not counted in `_metadata` row totals.

## entities

All 266 WDI reporting entities: 217 countries/economies and 49 aggregates (is_aggregate = true; World Bank groupings with empty Region in the source metadata, plus the residual 'Not classified' bucket INX). wb_code is the World Bank 3-letter code, not guaranteed ISO 3166-1 alpha-3 (e.g. XKX, CHI)

Rows: 266

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| wb_code | VARCHAR | 0.0% | ABW | entities.wb_code |
| entity_name | VARCHAR | 0.0% | Afghanistan |  |
| region | VARCHAR | 18.4% | East Asia & Pacific |  |
| income_group | VARCHAR | 18.4% | High income |  |
| special_notes | VARCHAR | 49.2% | 22 countries, stretching from the westernmost point of Africa, across the equ... |  |
| is_aggregate | BOOLEAN | 0.0% | false |  |

## observations

Dense entity x year x series grid 1960-2025: NULL value = not reported in the source; 0.0 = true reported zero. Nothing imputed or dropped

Rows: 52,668

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | NY.GDP.MKTP.KD.ZG | series.series_code |
| wb_code | VARCHAR | 0.0% | ABW | entities.wb_code |
| year | INTEGER | 0.0% | 1960 |  |
| value | DOUBLE | 11.9% | -0.000867174831171269 |  |

## series

The three WDI series in this slice, with explicit units and World Bank source notes

Rows: 3

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | NY.GDP.MKTP.KD.ZG | series.series_code |
| series_name | VARCHAR | 0.0% | GDP growth (annual %) |  |
| unit | VARCHAR | 0.0% | annual % |  |
| source_note | VARCHAR | 0.0% | Gross domestic product is the total income earned through the production of g... |  |
| source_organization | VARCHAR | 0.0% | Country official statistics, National Statistical Organizations and/or Centra... |  |

## original_scope_2000_2024


| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | NY.GDP.MKTP.KD.ZG | series.series_code |
| wb_code | VARCHAR | 0.0% | ABW | entities.wb_code |
| year | INTEGER | 0.0% | 2000 |  |
| value | DOUBLE | 3.7% | -0.00392531660746442 |  |
