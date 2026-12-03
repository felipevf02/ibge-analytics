import argparse
import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine

from ibge_analytics.clients.focus import FocusClient
from ibge_analytics.config import get_settings
from ibge_analytics.ingestion.window import window_start
from ibge_analytics.logging_setup import setup_logging
from ibge_analytics.storage.database import get_engine
from ibge_analytics.storage.focus import load_focus
from ibge_analytics.transform.focus import (
    BASES_CALCULO,
    MIN_YEAR,
    RECORTES,
    Recorte,
    normalize_focus,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Destino:
    raw_dir: Path
    processed_dir: Path
    engine: Engine | None  # None = não grava no banco


def fetch_year(client: FocusClient, recorte: Recorte, year: int, base_calculo: int) -> pd.DataFrame:
    odata_filter = (
        f"Data ge '{year}-01-01' and Data le '{year}-12-31' and baseCalculo eq {base_calculo}"
    )
    return pd.DataFrame(client.get_rows(recorte.entidade, odata_filter))


def process_year(
    client: FocusClient, recorte: Recorte, year: int, base_calculo: int, destino: Destino
) -> int:
    """Baixa, grava (Parquet bruto e tratado) e carrega um ano de um recorte. Devolve as linhas."""
    raw = fetch_year(client, recorte, year, base_calculo)
    logger.info("Focus %s %s base %s: %s linhas", recorte.nome, year, base_calculo, len(raw))
    if raw.empty:
        return 0

    sub = Path("focus") / f"recorte={recorte.nome}" / f"base={base_calculo}"
    for root in (destino.raw_dir, destino.processed_dir):
        (root / sub).mkdir(parents=True, exist_ok=True)
    raw.to_parquet(destino.raw_dir / sub / f"ano={year}.parquet", index=False)

    curated = normalize_focus(raw, recorte)
    curated.to_parquet(destino.processed_dir / sub / f"ano={year}.parquet", index=False)
    if destino.engine is not None:
        load_focus(destino.engine, curated)
    return len(curated)


def run(start: int, end: int, recortes: list[str], base_calculo: int, load: bool) -> int:
    if start < MIN_YEAR:
        raise ValueError(f"start deve ser >= {MIN_YEAR} (primeiro ano com dados do Focus)")
    if start > end:
        raise ValueError("start não pode ser maior que end")
    unknown = set(recortes) - set(RECORTES)
    if unknown:
        raise ValueError(f"recortes desconhecidos: {sorted(unknown)}; opções: {sorted(RECORTES)}")
    if base_calculo not in BASES_CALCULO:
        raise ValueError(f"base_calculo deve ser um de {BASES_CALCULO}")

    settings = get_settings()
    destino = Destino(settings.raw_dir, settings.processed_dir, get_engine() if load else None)
    total = 0
    with FocusClient() as client:
        for nome in recortes:
            recorte = RECORTES[nome]
            rows = sum(
                process_year(client, recorte, year, base_calculo, destino)
                for year in range(max(start, recorte.primeiro_ano), end + 1)
            )
            logger.info("Focus %s: %s linhas no total", nome, rows)
            total += rows
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestão do Boletim Focus (BCB).")
    window = parser.add_mutually_exclusive_group()
    window.add_argument("--start", type=int, default=MIN_YEAR)
    window.add_argument("--last-years", type=int, help="só os N últimos anos até --end")
    parser.add_argument("--end", type=int, default=date.today().year)
    parser.add_argument("--recorte", nargs="+", choices=sorted(RECORTES), default=sorted(RECORTES))
    parser.add_argument(
        "--base-calculo",
        type=int,
        choices=BASES_CALCULO,
        default=0,
        help="0 = janela mais longa (padrão); 1 = janela mais curta",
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
    run(start, args.end, args.recorte, args.base_calculo, load=not args.no_load)


if __name__ == "__main__":
    main()
