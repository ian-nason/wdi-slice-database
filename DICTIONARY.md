# World Development Indicators two-series slice Data Dictionary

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

Rows: 35,112

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | NY.GDP.PCAP.CD | series.series_code |
| wb_code | VARCHAR | 0.0% | ABW | entities.wb_code |
| year | INTEGER | 0.0% | 1960 |  |
| value | DOUBLE | 8.8% | 10.989 |  |

## series

The two WDI series in this slice, with explicit units and World Bank source notes

Rows: 2

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | NY.GDP.PCAP.CD | series.series_code |
| series_name | VARCHAR | 0.0% | GDP per capita (current US$) |  |
| unit | VARCHAR | 0.0% | current US$ |  |
| source_note | VARCHAR | 0.0% | Gross domestic product is the total income earned through the production of g... |  |
| source_organization | VARCHAR | 0.0% | Country official statistics, National Statistical Organizations and/or Centra... |  |
