from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import sqlalchemy as sa

from ibge_analytics.ingestion import bcb as ingestion
from ibge_analytics.ingestion.bcb import ingest_raw, year_chunks
from ibge_analytics.storage.bcb import bcb_sgs, load_bcb
from ibge_analytics.transform.bcb import CATALOGO, OUTPUT_COLUMNS, normalize_sgs

SERIE = CATALOGO[433]
ROWS = [
    {"data": "01/01/2023", "valor": "0.53"},
    {"data": "01/02/2023", "valor": ""},
    {"data": "01/03/2023", "valor": "0.71"},
]


@pytest.fixture
def engine() -> Iterator[sa.Engine]:
    eng = sa.create_engine("sqlite://")
    yield eng
    eng.dispose()


@pytest.fixture
def curated() -> pd.DataFrame:
    return normalize_sgs(pd.DataFrame(ROWS, dtype="string"), SERIE)


def _count(engine: sa.Engine) -> int:
    with engine.connect() as conn:
        return conn.execute(sa.select(sa.func.count()).select_from(bcb_sgs)).scalar_one()


def test_normalize_parses_dates_and_drops_empty_values(curated: pd.DataFrame) -> None:
    assert list(curated.columns) == OUTPUT_COLUMNS
    assert list(curated["data"]) == [pd.Timestamp("2023-01-01"), pd.Timestamp("2023-03-01")]
    assert list(curated["valor"]) == [0.53, 0.71]
    assert set(curated["serie_codigo"]) == {433}
    assert set(curated["serie_nome"]) == {SERIE.nome}


def test_normalize_rejects_duplicate_dates() -> None:
    raw = pd.DataFrame([ROWS[0], ROWS[0]], dtype="string")
    with pytest.raises(ValueError, match="duplicadas"):
        normalize_sgs(raw, SERIE)


def test_normalize_rejects_missing_columns() -> None:
    with pytest.raises(ValueError, match="Colunas ausentes"):
        normalize_sgs(pd.DataFrame({"data": ["01/01/2023"]}), SERIE)


def test_load_is_idempotent(engine: sa.Engine, curated: pd.DataFrame) -> None:
    assert load_bcb(engine, curated) == 2
    assert load_bcb(engine, curated) == 2
    assert _count(engine) == 2


def test_load_replaces_only_the_reloaded_range(engine: sa.Engine, curated: pd.DataFrame) -> None:
    load_bcb(engine, curated)
    revised = curated.assign(valor=[9.9, 8.8])
    load_bcb(engine, revised.iloc[:1])  # só 2023-01-01 é substituída
    later = curated.assign(data=pd.Timestamp("2024-01-01")).iloc[:1]
    load_bcb(engine, later)

    with engine.connect() as conn:
        values = dict(conn.execute(sa.select(bcb_sgs.c.data, bcb_sgs.c.valor)).all())
    assert len(values) == 3
    assert values[date(2023, 1, 1)] == 9.9
    assert values[date(2023, 3, 1)] == 0.71


def test_load_empty_frame_is_noop(engine: sa.Engine) -> None:
    assert load_bcb(engine, pd.DataFrame()) == 0


def test_year_chunks_respect_ten_year_limit() -> None:
    assert year_chunks(1995, 2026) == [(1995, 2004), (2005, 2014), (2015, 2024), (2025, 2026)]
    assert year_chunks(2025, 2026) == [(2025, 2026)]


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []

    def get_series(self, code: int, start: date, end: date) -> list[dict[str, str]]:
        self.calls.append((code, start, end))
        return ROWS if start.year == 2015 else []


def test_ingest_raw_chunks_and_writes_only_non_empty(tmp_path: Path) -> None:
    client = FakeClient()
    out = ingest_raw(client, SERIE, 1995, 2026, tmp_path)  # type: ignore[arg-type]

    assert [(c[1], c[2]) for c in client.calls] == [
        (date(1995, 1, 1), date(2004, 12, 31)),
        (date(2005, 1, 1), date(2014, 12, 31)),
        (date(2015, 1, 1), date(2024, 12, 31)),
        (date(2025, 1, 1), date(2026, 12, 31)),
    ]
    assert len(out) == len(ROWS)
    files = sorted(p.name for p in (tmp_path / "bcb" / "serie=433").glob("*.parquet"))
    assert files == ["anos=2015-2024.parquet"]


@pytest.mark.parametrize(
    ("start", "end", "codigos"),
    [(1990, 2000, [433]), (2020, 2010, [433]), (2020, 2021, [999999])],
)
def test_run_validates_arguments(start: int, end: int, codigos: list[int]) -> None:
    with pytest.raises(ValueError, match=r"start|séries"):
        ingestion.run(start, end, codigos, load=False)
