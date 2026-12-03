from collections.abc import Iterator

import pandas as pd
import pytest
import sqlalchemy as sa

from ibge_analytics.storage.pam import load_pam, pam_lavouras
from ibge_analytics.transform.pam import normalize_pam


@pytest.fixture
def engine() -> Iterator[sa.Engine]:
    eng = sa.create_engine("sqlite://")
    yield eng
    eng.dispose()


def _count(engine: sa.Engine) -> int:
    with engine.connect() as conn:
        return conn.execute(sa.select(sa.func.count()).select_from(pam_lavouras)).scalar_one()


def test_load_is_idempotent_and_keeps_nulls(engine: sa.Engine, raw_df: pd.DataFrame) -> None:
    curated = normalize_pam(raw_df)

    assert load_pam(engine, curated) == 3
    assert load_pam(engine, curated) == 3
    assert _count(engine) == 3

    with engine.connect() as conn:
        row = conn.execute(
            sa.select(pam_lavouras).where(
                pam_lavouras.c.territorio_codigo == "11",
                pam_lavouras.c.produto_codigo == "40124",
            )
        ).one()
    assert row.rendimento_medio_kg_ha is None
    assert row.area_plantada_ha == 0


def test_load_replaces_only_matching_year(engine: sa.Engine, raw_df: pd.DataFrame) -> None:
    curated = normalize_pam(raw_df)
    older = curated.assign(ano=2022)

    load_pam(engine, older)
    load_pam(engine, curated)

    assert _count(engine) == 6


def test_load_empty_frame_is_noop(engine: sa.Engine) -> None:
    assert load_pam(engine, pd.DataFrame()) == 0
