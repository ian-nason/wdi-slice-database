#!/usr/bin/env python3
"""Build a three-series World Development Indicators (WDI) slice as a native
DuckDB file.

SCOPE NOTE. The slice carries three series:

* ``SP.DYN.LE00.IN`` -- Life expectancy at birth, total (years)
* ``NY.GDP.PCAP.CD`` -- GDP per capita (current US$)
* ``NY.GDP.MKTP.KD.ZG`` -- GDP growth (annual %)

The original (pre-rebuild) datapond WDI slice selected ``NY.GDP.PCAP.CD`` +
``NY.GDP.MKTP.KD.ZG`` for 2000-2024 (its recovered handoff records that
scope exactly). The 2026-12-20 rebuild shipped ``SP.DYN.LE00.IN`` +
``NY.GDP.PCAP.CD`` over 1960-2025 before that handoff was recovered. This
build keeps the rebuild's full coverage unchanged, ADDS ``NY.GDP.MKTP.KD.ZG``
on the same dense grid, and exposes the original two-series 2000-2024 scope
as the documented view ``original_scope_2000_2024`` (266 x 2 x 25 = 13,300
rows, the original's recorded row count).

Source edition (pinned): the World Bank bulk-download CSV zips for each
indicator (``https://api.worldbank.org/v2/en/indicator/<code>?downloadformat=csv``),
WDI edition "Last Updated Date 2026-12-16" for all three zips (retrieved
2026-12-20 for the first two, 2026-12-21 for NY.GDP.MKTP.KD.ZG). All 266
entities (217 countries/economies + 49 aggregates incl. the residual "Not
classified" bucket INX), full published year range 1960-2025.

Deliberate semantics:
* The observation grid is DENSE: one row per entity x year x series, with
  missing source cells preserved as SQL NULL. NULL means "not reported";
  0.0 is a true reported zero. Nothing is imputed or dropped.
* Aggregates are distinguishable: ``entities.is_aggregate`` is true where
  the World Bank country metadata carries an empty Region (48 rows) and for
  ``INX`` ("Not classified", which ships without a metadata row).
* ``entities.wb_code`` is the World Bank 3-letter code. It coincides with
  ISO 3166-1 alpha-3 for most economies but NOT all: e.g. Kosovo ``XKX`` and
  Channel Islands ``CHI`` are WB-specific, and aggregate codes (``WLD``,
  ``EUU``, ...) are not ISO codes at all. No ISO mapping is invented.

Usage:
    python build_database.py --le-zip data/API_SP.DYN.LE00.IN_DS2_en_csv_v2.zip \
        --gdp-zip data/API_NY.GDP.PCAP.CD_DS2_en_csv_v2.zip \
        --growth-zip data/API_NY.GDP.MKTP.KD.ZG_DS2_en_csv_v2.zip \
        --out data/wdi-slice.duckdb
    python build_database.py --download --workdir data/   # refetch (will fail the
        pinned-hash gate if the World Bank has regenerated the files; re-pin then)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

SOURCE_PAGE = "https://datatopics.worldbank.org/world-development-indicators/"
TERMS_URL = "https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
ATTRIBUTION = ("World Development Indicators, The World Bank "
               "(CC BY 4.0, https://creativecommons.org/licenses/by/4.0/)")

WDI_EDITION = "2026-12-16"  # "Last Updated Date" inside both source files
YEAR_MIN, YEAR_MAX = 1960, 2025

SOURCES = {
    "SP.DYN.LE00.IN": {
        "url": "https://api.worldbank.org/v2/en/indicator/SP.DYN.LE00.IN?downloadformat=csv",
        "zip_sha256": "456a6ec5ffcb62b5365105785db414eb05af02a4fcfdae821ad9ba9bad10472a",
        "zip_bytes": 91360,
        "data_member": "API_SP.DYN.LE00.IN_DS2_en_csv_v2_372.csv",
        "meta_country_member": "Metadata_Country_API_SP.DYN.LE00.IN_DS2_en_csv_v2_372.csv",
        "meta_indicator_member": "Metadata_Indicator_API_SP.DYN.LE00.IN_DS2_en_csv_v2_372.csv",
    },
    "NY.GDP.PCAP.CD": {
        "url": "https://api.worldbank.org/v2/en/indicator/NY.GDP.PCAP.CD?downloadformat=csv",
        "zip_sha256": "124c8e7a67a5b6973a1cc2ae3a5c30e33cdd28863b5ab3332a1e12731ce84e72",
        "zip_bytes": 147888,
        "data_member": "API_NY.GDP.PCAP.CD_DS2_en_csv_v2_433.csv",
        "meta_country_member": "Metadata_Country_API_NY.GDP.PCAP.CD_DS2_en_csv_v2_433.csv",
        "meta_indicator_member": "Metadata_Indicator_API_NY.GDP.PCAP.CD_DS2_en_csv_v2_433.csv",
    },
    "NY.GDP.MKTP.KD.ZG": {
        "url": "https://api.worldbank.org/v2/en/indicator/NY.GDP.MKTP.KD.ZG?downloadformat=csv",
        "zip_sha256": "bb44debf30be3006cd9850e2c5068f16e5ae37cc9ef7344606cfcb7fead0d52f",
        "zip_bytes": 140959,
        "data_member": "API_NY.GDP.MKTP.KD.ZG_DS2_en_csv_v2_10984.csv",
        "meta_country_member": "Metadata_Country_API_NY.GDP.MKTP.KD.ZG_DS2_en_csv_v2_10984.csv",
        "meta_indicator_member": "Metadata_Indicator_API_NY.GDP.MKTP.KD.ZG_DS2_en_csv_v2_10984.csv",
    },
}

SERIES_UNITS = {
    "SP.DYN.LE00.IN": "years",
    "NY.GDP.PCAP.CD": "current US$",
    "NY.GDP.MKTP.KD.ZG": "annual %",
}

# The original (pre-rebuild) artifact's scope, recovered from its handoff:
# these two series, 2000-2024, one dense row per entity x series x year.
ORIGINAL_SCOPE_SERIES = ("NY.GDP.PCAP.CD", "NY.GDP.MKTP.KD.ZG")
ORIGINAL_SCOPE_YEARS = (2000, 2024)
ORIGINAL_SCOPE_VIEW = "original_scope_2000_2024"

BASELINE = {
    "entities": 266,
    "aggregates": 49,     # 48 empty-Region metadata rows + INX ("Not classified")
    "countries": 217,
    "series": 3,
    "years": YEAR_MAX - YEAR_MIN + 1,  # 66
    "observations": 266 * 3 * (YEAR_MAX - YEAR_MIN + 1),  # dense grid: 52,668
    "original_scope_rows": 266 * 2 * 25,  # the view: 13,300 (the original's recorded count)
}


class BuildError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url: str, dest: Path) -> None:
    print(f"downloading {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "datapond-build/0.1.5"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(dest, "wb") as out:
        n = 0
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            n += len(chunk)
            if n > (1 << 30):
                raise BuildError("download exceeded the 1 GiB cap")
            out.write(chunk)


def read_csv_text(b: bytes) -> list[list[str]]:
    return list(csv.reader(io.StringIO(b.decode("utf-8-sig"), newline="")))


def parse_source(zip_path: Path, code: str) -> dict:
    spec = SOURCES[code]
    got = sha256_file(zip_path)
    if zip_path.stat().st_size != spec["zip_bytes"] or got != spec["zip_sha256"]:
        raise BuildError(
            f"{zip_path.name}: got {zip_path.stat().st_size} B sha256 {got}; expected "
            f"{spec['zip_bytes']} B sha256 {spec['zip_sha256']}. The World Bank "
            "regenerates these files; re-pin the source edition before building.")
    z = zipfile.ZipFile(zip_path)
    rows = read_csv_text(z.read(spec["data_member"]))
    if rows[0][:2] != ["Data Source", "World Development Indicators"]:
        raise BuildError("unexpected data file preamble")
    lud = next(r[1] for r in rows if r and r[0] == "Last Updated Date")
    if lud != WDI_EDITION:
        raise BuildError(f"WDI edition changed: {lud} != pinned {WDI_EDITION}")
    hdr_i = next(i for i, r in enumerate(rows) if r and r[0] == "Country Name")
    hdr = rows[hdr_i]
    years = [c for c in hdr[4:] if c != ""]
    if [int(y) for y in years] != list(range(YEAR_MIN, YEAR_MAX + 1)):
        raise BuildError(f"year columns changed: {years[0]}..{years[-1]}")
    data = {}
    for r in rows[hdr_i + 1:]:
        if not r or not any(c != "" for c in r):
            continue
        name, wb_code, ind_name, ind_code = r[0], r[1], r[2], r[3]
        if ind_code != code:
            raise BuildError(f"unexpected indicator code {ind_code}")
        vals = r[4:4 + len(years)]
        data[wb_code] = {"name": name, "values": dict(zip((int(y) for y in years), vals))}

    meta = {}
    mrows = read_csv_text(z.read(spec["meta_country_member"]))
    mh = mrows[0]
    if mh[:5] != ["Country Code", "Region", "IncomeGroup", "SpecialNotes", "TableName"]:
        raise BuildError("country metadata layout changed")
    for r in mrows[1:]:
        if not r or r[0] == "":
            continue
        meta[r[0]] = {"region": r[1].strip(), "income_group": r[2].strip(),
                      "special_notes": r[3].strip(), "table_name": r[4].strip()}

    irows = read_csv_text(z.read(spec["meta_indicator_member"]))
    ih = dict(zip(irows[0], irows[1]))
    series = {"code": ih["INDICATOR_CODE"], "name": ih["INDICATOR_NAME"],
              "source_note": ih.get("SOURCE_NOTE", ""), "source_org": ih.get("SOURCE_ORGANIZATION", "")}
    if series["code"] != code:
        raise BuildError("indicator metadata does not match the requested code")
    member_hashes = {m: hashlib.sha256(z.read(m)).hexdigest() for m in
                     (spec["data_member"], spec["meta_country_member"], spec["meta_indicator_member"])}
    return {"data": data, "meta": meta, "series": series, "edition": lud,
            "member_sha256": member_hashes}


def build_db(parsed: dict[str, dict], out: Path) -> tuple[dict, dict]:
    import duckdb
    from datapond_build.metadata import (build_columns_table, ensure_metadata,
                                         export_dictionary, user_tables)

    codes = list(SOURCES)
    ents = {c: p["data"] for c, p in parsed.items()}
    sets = [set(d) for d in ents.values()]
    for s in sets[1:]:
        if s != sets[0]:
            raise BuildError(f"entity sets differ between the series: {sets[0] ^ s}")
    entities = sets[0]
    # The two 2026-12-20 zips carry byte-identical country metadata; the
    # entities table is built from it, unchanged, so every published entities
    # row is preserved. The NY.GDP.MKTP.KD.ZG zip appends national-accounts
    # text to two special_notes entries (SOM, SYR); it must agree on every
    # classification field, and its special_notes must extend (never
    # contradict) the retained text.
    metas = {c: parsed[c]["meta"] for c in codes}
    if metas["SP.DYN.LE00.IN"] != metas["NY.GDP.PCAP.CD"]:
        raise BuildError("country metadata differs between the two 2026-12-20 source zips")
    meta = metas["SP.DYN.LE00.IN"]
    growth_meta = metas["NY.GDP.MKTP.KD.ZG"]
    if set(growth_meta) != set(meta):
        raise BuildError("NY.GDP.MKTP.KD.ZG country metadata entity set differs")
    for k, m in meta.items():
        g = growth_meta[k]
        for f in ("region", "income_group", "table_name"):
            if m[f] != g[f]:
                raise BuildError(f"NY.GDP.MKTP.KD.ZG metadata {f} differs for {k}")
        if not g["special_notes"].startswith(m["special_notes"]):
            raise BuildError(f"NY.GDP.MKTP.KD.ZG special_notes contradicts retained text for {k}")

    missing_meta = sorted(entities - set(meta))
    if missing_meta != ["INX"]:
        raise BuildError(f"entities without metadata changed: {missing_meta}")

    def is_aggregate(code: str) -> bool:
        if code == "INX":
            return True  # "Not classified" residual bucket; not a geography
        return meta[code]["region"] == ""

    obs_count = 0
    nulls = 0
    zeros = 0

    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    con = duckdb.connect(str(out))
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=2")
    con.execute("""
        CREATE TABLE entities (
            wb_code VARCHAR PRIMARY KEY,
            entity_name VARCHAR NOT NULL,
            region VARCHAR,
            income_group VARCHAR,
            special_notes VARCHAR,
            is_aggregate BOOLEAN NOT NULL
        )""")
    con.execute("""
        CREATE TABLE series (
            series_code VARCHAR PRIMARY KEY,
            series_name VARCHAR NOT NULL,
            unit VARCHAR NOT NULL,
            source_note VARCHAR,
            source_organization VARCHAR
        )""")
    con.execute("""
        CREATE TABLE observations (
            series_code VARCHAR,
            wb_code VARCHAR,
            year INTEGER,
            value DOUBLE,
            PRIMARY KEY (series_code, wb_code, year)
        )""")

    any_data = next(iter(parsed.values()))["data"]
    ent_rows = []
    for code in sorted(entities):
        name = any_data[code]["name"]
        m = meta.get(code, {})
        ent_rows.append((code, name, m.get("region") or None, m.get("income_group") or None,
                         m.get("special_notes") or None, is_aggregate(code)))
    con.executemany("INSERT INTO entities VALUES (?,?,?,?,?,?)", ent_rows)

    for c in codes:
        s = parsed[c]["series"]
        con.execute("INSERT INTO series VALUES (?,?,?,?,?)",
                    [s["code"], s["name"], SERIES_UNITS[c], s["source_note"] or None,
                     s["source_org"] or None])

    obs_rows = []
    for c in codes:
        for code in sorted(entities):
            values = parsed[c]["data"][code]["values"]
            for year in range(YEAR_MIN, YEAR_MAX + 1):
                raw = values[year]
                val = float(raw) if raw != "" else None
                if val is None:
                    nulls += 1
                elif val == 0.0:
                    zeros += 1
                obs_rows.append((c, code, year, val))
                obs_count += 1
    con.executemany("INSERT INTO observations VALUES (?,?,?,?)", obs_rows)

    con.execute(f"""
        CREATE VIEW {ORIGINAL_SCOPE_VIEW} AS
        SELECT series_code, wb_code, year, value
        FROM observations
        WHERE series_code IN ('NY.GDP.PCAP.CD', 'NY.GDP.MKTP.KD.ZG')
          AND year BETWEEN 2000 AND 2024""")
    view_rows, view_nulls, view_zeros = con.execute(
        f"SELECT count(*), count(*) FILTER (value IS NULL), "
        f"count(*) FILTER (value = 0.0) FROM {ORIGINAL_SCOPE_VIEW}").fetchone()

    obs = {
        "entities": len(entities),
        "aggregates": sum(1 for r in ent_rows if r[5]),
        "countries": sum(1 for r in ent_rows if not r[5]),
        "series": len(codes),
        "years": YEAR_MAX - YEAR_MIN + 1,
        "observations": obs_count,
        "original_scope_rows": view_rows,
        "null_values": nulls,
        "true_zero_values": zeros,
        "original_scope_nulls": view_nulls,
        "original_scope_true_zeros": view_zeros,
    }
    mism = {k: (BASELINE[k], obs[k]) for k in BASELINE if obs[k] != BASELINE[k]}
    if mism:
        raise BuildError(f"baseline reconciliation failed: {mism}")

    descriptions = {
        "entities": ("All 266 WDI reporting entities: 217 countries/economies and 49 aggregates "
                     "(is_aggregate = true; World Bank groupings with empty Region in the source "
                     "metadata, plus the residual 'Not classified' bucket INX). wb_code is the "
                     "World Bank 3-letter code, not guaranteed ISO 3166-1 alpha-3 (e.g. XKX, CHI)"),
        "series": "The three WDI series in this slice, with explicit units and World Bank source notes",
        "observations": ("Dense entity x year x series grid 1960-2025: NULL value = not reported "
                         "in the source; 0.0 = true reported zero. Nothing imputed or dropped"),
    }
    join_hints = {"wb_code": "entities.wb_code", "series_code": "series.series_code"}
    # _metadata covers the three data tables only (the view adds no rows and
    # must not inflate row totals); the view is documented in _columns and in
    # the dictionary.
    tables = user_tables(con)
    ensure_metadata(con, descriptions=descriptions, tables=tables,
                    source_url=SOURCE_PAGE, license="CC BY 4.0 (World Bank WDI)",
                    replace=True)
    tables_and_view = tables + [ORIGINAL_SCOPE_VIEW]
    build_columns_table(con, join_hints=join_hints, tables=tables_and_view, quiet=True)
    export_dictionary(con, Path(__file__).resolve().parent / "DICTIONARY.md",
                      title="World Development Indicators three-series slice Data Dictionary",
                      intro=[
                          "Three data tables (entities, series, observations) and one view.",
                          "",
                          f"`{ORIGINAL_SCOPE_VIEW}` is a VIEW over `observations` (it adds no",
                          "rows): GDP per capita (NY.GDP.PCAP.CD) + GDP growth",
                          "(NY.GDP.MKTP.KD.ZG), 2000-2024 -- the exact scope of the original",
                          "datapond WDI slice (266 x 2 x 25 = 13,300 rows), at this artifact's",
                          "WDI edition. It is not counted in `_metadata` row totals.",
                      ],
                      tables=tables_and_view, style="registry")
    counts = {t: con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in tables_and_view}
    con.execute("CHECKPOINT")
    con.close()
    return counts, obs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--le-zip", type=Path, help="path to the SP.DYN.LE00.IN bulk zip")
    ap.add_argument("--gdp-zip", type=Path, help="path to the NY.GDP.PCAP.CD bulk zip")
    ap.add_argument("--growth-zip", type=Path, help="path to the NY.GDP.MKTP.KD.ZG bulk zip")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--workdir", type=Path, default=Path("data"))
    ap.add_argument("--out", type=Path, default=Path("data/wdi-slice.duckdb"))
    ap.add_argument("--validation-out", type=Path, default=None)
    args = ap.parse_args(argv)

    le_zip, gdp_zip, growth_zip = args.le_zip, args.gdp_zip, args.growth_zip
    if args.download:
        args.workdir.mkdir(parents=True, exist_ok=True)
        le_zip = args.workdir / "API_SP.DYN.LE00.IN_DS2_en_csv_v2.zip"
        gdp_zip = args.workdir / "API_NY.GDP.PCAP.CD_DS2_en_csv_v2.zip"
        growth_zip = args.workdir / "API_NY.GDP.MKTP.KD.ZG_DS2_en_csv_v2.zip"
        fetch(SOURCES["SP.DYN.LE00.IN"]["url"], le_zip)
        fetch(SOURCES["NY.GDP.PCAP.CD"]["url"], gdp_zip)
        fetch(SOURCES["NY.GDP.MKTP.KD.ZG"]["url"], growth_zip)
    if not le_zip or not gdp_zip or not growth_zip:
        ap.error("--le-zip, --gdp-zip and --growth-zip are required unless --download is given")

    parsed = {
        "SP.DYN.LE00.IN": parse_source(le_zip, "SP.DYN.LE00.IN"),
        "NY.GDP.PCAP.CD": parse_source(gdp_zip, "NY.GDP.PCAP.CD"),
        "NY.GDP.MKTP.KD.ZG": parse_source(growth_zip, "NY.GDP.MKTP.KD.ZG"),
    }
    counts, obs = build_db(parsed, args.out)
    receipt = {
        "baseline": BASELINE,
        "observed": obs,
        "table_rows": counts,
        "edition": {"wdi_last_updated": WDI_EDITION,
                    "retrieved": {"SP.DYN.LE00.IN": "2026-12-20", "NY.GDP.PCAP.CD": "2026-12-20",
                                  "NY.GDP.MKTP.KD.ZG": "2026-12-21"}},
        "scope_note": ("Three series. SP.DYN.LE00.IN + NY.GDP.PCAP.CD (1960-2025) are the "
                       "2026-12-20 rebuild's coverage, preserved unchanged. NY.GDP.MKTP.KD.ZG "
                       "was added 2026-12-21 after the original artifact's handoff was "
                       "recovered; the view " + ORIGINAL_SCOPE_VIEW + " exposes the original "
                       "two-series 2000-2024 scope (NY.GDP.PCAP.CD + NY.GDP.MKTP.KD.ZG)."),
        "sources": {c: {"url": SOURCES[c]["url"], "zip_sha256": SOURCES[c]["zip_sha256"],
                        "zip_bytes": SOURCES[c]["zip_bytes"],
                        "member_sha256": parsed[c]["member_sha256"]} for c in SOURCES},
        "rights": {"license": "CC BY 4.0", "terms_url": TERMS_URL,
                   "license_url": LICENSE_URL, "attribution": ATTRIBUTION,
                   "date_checked": "2026-12-20"},
        "reconciled": True,
    }
    if args.validation_out:
        args.validation_out.parent.mkdir(parents=True, exist_ok=True)
        args.validation_out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"table_rows": counts, "observed": obs, "reconciled": True}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
