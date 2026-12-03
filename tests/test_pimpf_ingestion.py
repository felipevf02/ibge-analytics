from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from ibge_analytics.ingestion import pimpf as ingestion
from ibge_analytics.ingestion.pimpf import ingest_raw
from ibge_analytics.transform.pimpf import RECORTES


class FakeClient:
    def __init__(self, rows: list[dict[str, str]]) -> None:
        self.rows = rows
        self.calls: list[dict[str, Any]] = []

    def get_table(self, **kwargs: Any) -> list[dict[str, str]]:
        self.calls.append(kwargs)
        return self.rows if kwargs["period"].startswith("2023") else []


def test_ingest_raw_writes_one_parquet_per_level_and_year(
    tmp_path: Path, pimpf_rows: list[dict[str, str]]
) -> None:
    client = FakeClient(pimpf_rows)
    recorte = RECORTES["atividades"]
    out = ingest_raw(client, recorte, range(2022, 2024), tmp_path)  # type: ignore[arg-type]

    assert len(client.calls) == 6
    assert {c["period"] for c in client.calls} == {"202201-202212", "202301-202312"}
    assert {c["table"] for c in client.calls} == {8888}
    assert len(out) == 3 * len(pimpf_rows)
    base = tmp_path / "pimpf" / "recorte=atividades"
    assert len(list(base.glob("nivel=*/ano=2023.parquet"))) == 3
    assert not list(base.glob("nivel=*/ano=2022.parquet"))
    assert len(pd.read_parquet(base / "nivel=3" / "ano=2023.parquet")) == len(pimpf_rows)


@pytest.mark.parametrize(
    ("start", "end", "recortes"),
    [(2001, 2010, ["atividades"]), (2020, 2010, ["atividades"]), (2020, 2021, ["outro"])],
)
def test_run_validates_arguments(start: int, end: int, recortes: list[str]) -> None:
    with pytest.raises(ValueError, match=r"start|recortes"):
        ingestion.run(start, end, recortes, load=False)
