import argparse
import logging
from datetime import date
from pathlib import Path

import pandas as pd

from ibge_analytics.clients.sidra import SidraClient
from ibge_analytics.config import get_settings
from ibge_analytics.ingestion.window import window_start
from ibge_analytics.logging_setup import setup_logging
from ibge_analytics.storage.database import get_engine
from ibge_analytics.storage.pam import load_pam
from ibge_analytics.transform.pam import (
    MIN_YEAR,
    PAM_CLASSIFICATION,
    PAM_TABLE,
    VARIABLE_COLUMNS,
    normalize_pam,
)

logger = logging.getLogger(__name__)

LEVELS = {1: "Brasil", 2: "Grande Região", 3: "Unidade da Federação"}


def fetch_year(client: SidraClient, year: int, level: int) -> pd.DataFrame:
    rows = client.get_table(
        table=PAM_TABLE,
        level=level,
        variables=[int(v) for v in VARIABLE_COLUMNS],
        period=str(year),
        classification=PAM_CLASSIFICATION,
    )
    return pd.DataFrame(rows, dtype="string")


def ingest_raw(client: SidraClient, years: range, level: int, raw_dir: Path) -> pd.DataFrame:
    """Baixa cada ano e grava o Parquet bruto em `raw_dir/pam/nivel=N/ano=YYYY.parquet`."""
    target = raw_dir / "pam" / f"nivel={level}"
    target.mkdir(parents=True, exist_ok=True)
    frames = []
    for year in years:
        df = fetch_year(client, year, level)
        logger.info("PAM %s nível %s: %s linhas", year, level, len(df))
        if df.empty:
            continue
        df.to_parquet(target / f"ano={year}.parquet", index=False)
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def run(start: int, end: int, level: int, load: bool) -> pd.DataFrame:
    if start < MIN_YEAR:
        raise ValueError(f"start deve ser >= {MIN_YEAR} (valores anteriores usam outras moedas)")
    if start > end:
        raise ValueError("start não pode ser maior que end")
    if level not in LEVELS:
        raise ValueError(f"level deve ser um de {sorted(LEVELS)}")

    settings = get_settings()
    with SidraClient() as client:
        raw = ingest_raw(client, range(start, end + 1), level, settings.raw_dir)
    if raw.empty:
        logger.warning("Nenhum dado retornado pelo SIDRA.")
        return raw

    curated = normalize_pam(raw)
    out = settings.processed_dir / "pam"
    out.mkdir(parents=True, exist_ok=True)
    curated.to_parquet(out / f"pam_nivel{level}_{start}_{end}.parquet", index=False)
    logger.info("PAM normalizado: %s linhas", len(curated))

    if load:
        inserted = load_pam(get_engine(), curated)
        logger.info("PAM carregado no banco: %s linhas", inserted)
    return curated


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestão da PAM (IBGE SIDRA, tabela 5457).")
    window = parser.add_mutually_exclusive_group()
    window.add_argument("--start", type=int, default=MIN_YEAR)
    window.add_argument("--last-years", type=int, help="só os N últimos anos até --end")
    parser.add_argument("--end", type=int, default=date.today().year)
    parser.add_argument(
        "--level", type=int, default=3, choices=sorted(LEVELS), help="1=Brasil, 2=Região, 3=UF"
    )
    parser.add_argument("--no-load", action="store_true", help="não grava no PostgreSQL")
    args = parser.parse_args()

    start = args.start
    if args.last_years is not None:
        try:
            start = window_start(args.end, args.last_years, MIN_YEAR)
        except ValueError as exc:
            parser.error(str(exc))

    setup_logging(get_settings().log_level)
    run(start, args.end, args.level, load=not args.no_load)


if __name__ == "__main__":
    main()
