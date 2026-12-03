from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pandas as pd
import pytest
import respx
import sqlalchemy as sa

from ibge_analytics.clients import focus as focus_client
from ibge_analytics.clients.focus import FOCUS_BASE_URL, FocusClient, TruncatedResponseError
from ibge_analytics.ingestion import focus as ingestion
from ibge_analytics.ingestion.focus import Destino, process_year
from ibge_analytics.storage.focus import bcb_focus, load_focus
from ibge_analytics.transform.focus import OUTPUT_COLUMNS, RECORTES, normalize_focus

ANUAL = RECORTES["anual"]
SELIC = RECORTES["selic"]


def anual_row(**over: Any) -> dict[str, Any]:
    row = {
        "Indicador": "PIB Total",
        "IndicadorDetalhe": None,
        "Data": "2026-11-27",
        "DataReferencia": "2026",
        "Media": 2.1,
        "Mediana": 2.0,
        "DesvioPadrao": 0.3,
        "Minimo": 1.0,
        "Maximo": 3.0,
        "numeroRespondentes": 41,
        "baseCalculo": 0,
    }
    return row | over


@pytest.fixture
def raw_anual() -> pd.DataFrame:
    return pd.DataFrame(
        [
            anual_row(),
            anual_row(Indicador="Balança comercial", IndicadorDetalhe="Saldo", Mediana=80.5),
            anual_row(Data="2010-01-04", numeroRespondentes=None),
        ]
    )


@pytest.fixture
def engine() -> Iterator[sa.Engine]:
    eng = sa.create_engine("sqlite://")
    yield eng
    eng.dispose()


def _count(engine: sa.Engine) -> int:
    with engine.connect() as conn:
        return conn.execute(sa.select(sa.func.count()).select_from(bcb_focus)).scalar_one()


@respx.mock
def test_client_encodes_spaces_as_percent_20_and_unwraps_value() -> None:
    route = respx.get(url__startswith=f"{FOCUS_BASE_URL}/ExpectativasMercadoAnuais").mock(
        return_value=httpx.Response(200, json={"value": [{"Indicador": "IPCA"}]})
    )
    with FocusClient() as client:
        rows = client.get_rows(
            "ExpectativasMercadoAnuais", "Data ge '2025-01-01' and baseCalculo eq 0"
        )

    raw_url = str(route.calls[0].request.url)
    assert "+" not in raw_url
    assert "%20" in raw_url
    query = parse_qs(urlparse(raw_url).query)
    assert query["$filter"] == ["Data ge '2025-01-01' and baseCalculo eq 0"]
    assert rows == [{"Indicador": "IPCA"}]


@respx.mock
def test_client_refuses_truncated_response(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(focus_client, "MAX_ROWS", 2)
    respx.get(url__startswith=FOCUS_BASE_URL).mock(
        return_value=httpx.Response(200, json={"value": [{}, {}]})
    )
    with FocusClient() as client, pytest.raises(TruncatedResponseError):
        client.get_rows("ExpectativasMercadoAnuais", "Data ge '2025-01-01'")


def test_normalize_unifies_columns_and_fills_blank_detail(raw_anual: pd.DataFrame) -> None:
    out = normalize_focus(raw_anual, ANUAL)

    assert list(out.columns) == OUTPUT_COLUMNS
    assert set(out["recorte"]) == {"anual"}
    saldo = out[out["indicador_detalhe"] == "Saldo"].iloc[0]
    assert saldo["mediana"] == 80.5
    assert (out["indicador_detalhe"] == "").sum() == 2
    old = out[out["data"] == pd.Timestamp("2010-01-04")].iloc[0]
    assert pd.isna(old["numero_respondentes"])
    assert out["numero_respondentes"].notna().sum() == 2


def test_normalize_selic_uses_reuniao_as_reference() -> None:
    raw = pd.DataFrame([anual_row(Indicador="Selic", Reuniao="R7/2028")]).drop(
        columns=["DataReferencia", "IndicadorDetalhe"]
    )
    out = normalize_focus(raw, SELIC)
    assert out["data_referencia"].iloc[0] == "R7/2028"
    assert out["indicador_detalhe"].iloc[0] == ""


def test_normalize_rejects_duplicates_and_missing_columns(raw_anual: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="duplicadas"):
        normalize_focus(pd.concat([raw_anual, raw_anual.iloc[:1]]), ANUAL)
    with pytest.raises(ValueError, match="Colunas ausentes"):
        normalize_focus(raw_anual.drop(columns=["Mediana"]), ANUAL)


def test_load_is_idempotent_and_stores_nulls(engine: sa.Engine, raw_anual: pd.DataFrame) -> None:
    curated = normalize_focus(raw_anual, ANUAL)
    assert load_focus(engine, curated) == 3
    assert load_focus(engine, curated) == 3
    assert _count(engine) == 3

    with engine.connect() as conn:
        row = conn.execute(sa.select(bcb_focus).where(bcb_focus.c.data == date(2010, 1, 4))).one()
    assert row.numero_respondentes is None
    assert row.indicador_detalhe == ""


def test_load_replaces_only_the_reloaded_range(engine: sa.Engine, raw_anual: pd.DataFrame) -> None:
    curated = normalize_focus(raw_anual, ANUAL)
    load_focus(engine, curated)
    load_focus(engine, curated[curated["data"] == "2026-11-27"].assign(mediana=9.9))

    with engine.connect() as conn:
        medians = {
            (r.data, r.indicador_detalhe): r.mediana
            for r in conn.execute(sa.select(bcb_focus)).all()
        }
    assert medians[(date(2026, 11, 27), "")] == 9.9
    assert medians[(date(2010, 1, 4), "")] == 2.0
    assert len(medians) == 3


def test_load_empty_frame_is_noop(engine: sa.Engine) -> None:
    assert load_focus(engine, pd.DataFrame()) == 0


class FakeClient:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.calls: list[tuple[str, str]] = []

    def get_rows(self, entity: str, odata_filter: str) -> list[dict[str, Any]]:
        self.calls.append((entity, odata_filter))
        return self.rows if "'2026-01-01'" in odata_filter else []


def test_process_year_writes_parquet_and_loads(
    tmp_path: Path, engine: sa.Engine, raw_anual: pd.DataFrame
) -> None:
    client = FakeClient(raw_anual.to_dict("records"))
    destino = Destino(tmp_path / "raw", tmp_path / "processed", engine)

    assert process_year(client, ANUAL, 2026, 0, destino) == 3  # type: ignore[arg-type]
    assert process_year(client, ANUAL, 2025, 0, destino) == 0  # type: ignore[arg-type]

    assert client.calls[0] == (
        "ExpectativasMercadoAnuais",
        "Data ge '2026-01-01' and Data le '2026-12-31' and baseCalculo eq 0",
    )
    rel = Path("focus/recorte=anual/base=0/ano=2026.parquet")
    assert (tmp_path / "raw" / rel).exists()
    assert (tmp_path / "processed" / rel).exists()
    assert not (tmp_path / "raw" / "focus/recorte=anual/base=0/ano=2025.parquet").exists()
    assert _count(engine) == 3


def test_process_year_without_engine_does_not_load(tmp_path: Path, raw_anual: pd.DataFrame) -> None:
    client = FakeClient(raw_anual.to_dict("records"))
    destino = Destino(tmp_path / "raw", tmp_path / "processed", None)
    assert process_year(client, ANUAL, 2026, 0, destino) == 3  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("start", "end", "recortes", "base"),
    [
        (1998, 2010, ["anual"], 0),
        (2020, 2010, ["anual"], 0),
        (2020, 2021, ["outro"], 0),
        (2020, 2021, ["anual"], 7),
    ],
)
def test_run_validates_arguments(start: int, end: int, recortes: list[str], base: int) -> None:
    with pytest.raises(ValueError, match=r"start|recortes|base_calculo"):
        ingestion.run(start, end, recortes, base, load=False)
