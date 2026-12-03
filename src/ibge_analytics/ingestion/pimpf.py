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
from ibge_analytics.storage.pimpf import load_pimpf
from ibge_analytics.transform.pimpf import (
    MIN_YEAR,
    RECORTES,
    VARIABLE_COLUMNS,
    Recorte,
    normalize_pimpf,
)

logger = logging.getLogger(__name__)


def fetch_year(client: SidraClient, recorte: Recorte, level: int, year: int) -> pd.DataFrame:
    rows = client.get_table(
        table=recorte.tabela,
        level=level,
        variables=[int(v) for v in VARIABLE_COLUMNS],
        period=f"{year}01-{year}12",
        classification=recorte.classificacao,
    )
    return pd.DataFrame(rows, dtype="string")


def ingest_raw(client: SidraClient, recorte: Recorte, years: range, raw_dir: Path) -> pd.DataFrame:
    """Baixa cada nível/ano e grava `raw_dir/pimpf/recorte=R/nivel=N/ano=YYYY.parquet`."""
    frames = []
    for level in recorte.niveis:
        target = raw_dir / "pimpf" / f"recorte={recorte.nome}" / f"nivel={level}"
        target.mkdir(parents=True, exist_ok=True)
        for year in years:
            df = fetch_year(client, recorte, level, year)
            logger.info("PIM-PF %s nível %s %s: %s linhas", recorte.nome, level, year, len(df))
            if df.empty:
                continue
            df.to_parquet(target / f"ano={year}.parquet", index=False)
            frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def run(start: int, end: int, recortes: list[str], load: bool) -> dict[str, pd.DataFrame]:
    if start < MIN_YEAR:
        raise ValueError(f"start deve ser >= {MIN_YEAR} (início da série no SIDRA)")
    if start > end:
        raise ValueError("start não pode ser maior que end")
    unknown = set(recortes) - set(RECORTES)
    if unknown:
        raise ValueError(f"recortes desconhecidos: {sorted(unknown)}; opções: {sorted(RECORTES)}")

    settings = get_settings()
    out = settings.processed_dir / "pimpf"
    out.mkdir(parents=True, exist_ok=True)
    result: dict[str, pd.DataFrame] = {}

    with SidraClient() as client:
        for nome in recortes:
            raw = ingest_raw(client, RECORTES[nome], range(start, end + 1), settings.raw_dir)
            if raw.empty:
                logger.warning("Nenhum dado retornado pelo SIDRA para %s.", nome)
                continue
            curated = normalize_pimpf(raw, nome)
            curated.to_parquet(out / f"pimpf_{nome}_{start}_{end}.parquet", index=False)
            logger.info("PIM-PF %s normalizado: %s linhas", nome, len(curated))
            if load:
                inserted = load_pimpf(get_engine(), curated)
                logger.info("PIM-PF %s carregado: %s linhas", nome, inserted)
            result[nome] = curated
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestão da PIM-PF (IBGE SIDRA).")
    window = parser.add_mutually_exclusive_group()
    window.add_argument("--start", type=int, default=MIN_YEAR)
    window.add_argument("--last-years", type=int, help="só os N últimos anos até --end")
    parser.add_argument("--end", type=int, default=date.today().year)
    parser.add_argument("--recorte", nargs="+", choices=sorted(RECORTES), default=sorted(RECORTES))
    parser.add_argument("--no-load", action="store_true", help="não grava no PostgreSQL")
    args = parser.parse_args()

    start = args.start
    if args.last_years is not None:
        try:
            start = window_start(args.end, args.last_years, MIN_YEAR)
        except ValueError as exc:
            parser.error(str(exc))

    setup_logging(get_settings().log_level)
    run(start, args.end, args.recorte, load=not args.no_load)


if __name__ == "__main__":
    main()
