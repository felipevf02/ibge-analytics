import pytest

from ibge_analytics.ingestion.window import window_start


def test_window_includes_end_year() -> None:
    assert window_start(end=2026, last_years=2, min_year=2002) == 2025
    assert window_start(end=2026, last_years=1, min_year=2002) == 2026


def test_window_is_clamped_to_min_year() -> None:
    assert window_start(end=2003, last_years=10, min_year=2002) == 2002


def test_window_rejects_non_positive() -> None:
    with pytest.raises(ValueError, match="last_years"):
        window_start(end=2026, last_years=0, min_year=2002)
