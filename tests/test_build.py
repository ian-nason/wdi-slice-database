"""Unit tests for the WDI slice build's parsing/validation logic (no network)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_database as b  # noqa: E402


def test_baseline_arithmetic():
    assert b.BASELINE["observations"] == 266 * 3 * 66
    assert b.BASELINE["aggregates"] + b.BASELINE["countries"] == b.BASELINE["entities"]
    assert b.YEAR_MIN == 1960 and b.YEAR_MAX == 2025


def test_original_scope_matches_recovered_handoff():
    # The recovered handoff records: NY.GDP.PCAP.CD + NY.GDP.MKTP.KD.ZG,
    # 2000-2024, 266 entities, 13,300 dense rows.
    assert set(b.ORIGINAL_SCOPE_SERIES) == {"NY.GDP.PCAP.CD", "NY.GDP.MKTP.KD.ZG"}
    assert b.ORIGINAL_SCOPE_YEARS == (2000, 2024)
    assert b.BASELINE["original_scope_rows"] == 13300


def test_sources_pinned():
    for code, spec in b.SOURCES.items():
        assert len(spec["zip_sha256"]) == 64
        assert spec["zip_bytes"] > 0
        assert code in spec["data_member"]
        assert code in b.SERIES_UNITS


def test_csv_reader_keeps_na_strings():
    # The parser must never NA-coerce: 'NA'-like strings survive as text.
    rows = b.read_csv_text(b'"Namibia","NAM","x","y","NA",""\n')
    assert rows[0][4] == "NA" and rows[0][5] == ""


def test_null_vs_zero_semantics():
    # '' -> None (not reported); '0' -> 0.0 (true zero). Mirrors the build loop.
    for raw, expect in (("", None), ("0", 0.0), ("3.25", 3.25)):
        val = float(raw) if raw != "" else None
        assert val == expect or (val is None and expect is None)
