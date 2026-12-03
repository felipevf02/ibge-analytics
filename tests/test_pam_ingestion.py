from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from ibge_analytics.ingestion import pam as ingestion
from ibge_analytics.ingestion.pam import ingest_raw


class FakeClient:
    def __init__(self, rows: list[dict[str, str]]) -> None:
        self.rows = rows
        self.calls: list[dict[str, Any]] = []

    def get_table(self, **kwargs: Any) -> list[dict[str, str]]:
        self.calls.append(kwargs)
        return self.rows if kwargs["period"] == "2023" else []


def test_ingest_raw_writes_one_parquet_per_year(
    tmp_path: Path, raw_rows: list[dict[str, str]]
) -> None:
    client = FakeClient(raw_rows)
    out = ingest_raw(client, range(2022, 2024), level=3, raw_dir=tmp_path)  # type: ignore[arg-type]

    assert [c["period"] for c in client.calls] == ["2022", "2023"]
    assert len(out) == len(raw_rows)
    saved = pd.read_parquet(tmp_path / "pam" / "nivel=3" / "ano=2023.parquet")
    assert len(saved) == len(raw_rows)
    assert not (tmp_path / "pam" / "nivel=3" / "ano=2022.parquet").exists()


@pytest.mark.parametrize(
    ("start", "end", "level"),
    [(1990, 2000, 3), (2020, 2010, 3), (2020, 2021, 6)],
)
def test_run_validates_arguments(start: int, end: int, level: int) -> None:
    with pytest.raises(ValueError, match=r"start|level"):
        ingestion.run(start, end, level, load=False)
