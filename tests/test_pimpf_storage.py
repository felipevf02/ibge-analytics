from collections.abc import Iterator

import pandas as pd
import pytest
import sqlalchemy as sa

from ibge_analytics.storage.pimpf import load_pimpf, pimpf_producao_industrial
from ibge_analytics.transform.pimpf import normalize_pimpf


@pytest.fixture
def engine() -> Iterator[sa.Engine]:
    eng = sa.create_engine("sqlite://")
    yield eng
    eng.dispose()


def _count(engine: sa.Engine) -> int:
    with engine.connect() as conn:
        return conn.execute(
            sa.select(sa.func.count()).select_from(pimpf_producao_industrial)
        ).scalar_one()


def test_load_is_idempotent_and_keeps_nulls(engine: sa.Engine, pimpf_df: pd.DataFrame) -> None:
    curated = normalize_pimpf(pimpf_df, "atividades")

    assert load_pimpf(engine, curated) == 2
    assert load_pimpf(engine, curated) == 2
    assert _count(engine) == 2

    table = pimpf_producao_industrial
    with engine.connect() as conn:
        row = conn.execute(sa.select(table).where(table.c.territorio_codigo == "13")).one()
    assert row.indice_base_2022 is None
    assert row.var_anual_pct == 0
    assert row.mes.isoformat() == "2023-01-01"


def test_load_keeps_months_outside_reloaded_range(
    engine: sa.Engine, pimpf_df: pd.DataFrame
) -> None:
    curated = normalize_pimpf(pimpf_df, "atividades")
    later = curated.assign(mes=pd.Timestamp("2024-01-01"))

    load_pimpf(engine, curated)
    load_pimpf(engine, later)

    assert _count(engine) == 4


def test_load_empty_frame_is_noop(engine: sa.Engine) -> None:
    assert load_pimpf(engine, pd.DataFrame()) == 0
