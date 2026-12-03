import argparse
import logging
from datetime import date
from pathlib import Path

import pandas as pd

from ibge_analytics.clients.bcb import BcbSgsClient
from ibge_analytics.config import get_settings
from ibge_analytics.ingestion.window import window_start
from ibge_analytics.logging_setup import setup_logging
from ibge_analytics.storage.bcb import load_bcb
from ibge_analytics.storage.database import get_engine
from ibge_analytics.transform.bcb import CATALOGO, MIN_YEAR, SgsSerie, normalize_sgs

logger = logging.getLogger(__name__)

MAX_WINDOW_YEARS = 10  # limite do SGS para séries diárias


def year_chunks(start: int, end: int, size: int = MAX_WINDOW_YEARS) -> list[tuple[int, int]]:
    return [(year, min(year + size - 1, end)) for year in range(start, end + 1, size)]


def ingest_raw(
    client: BcbSgsClient, serie: SgsSerie, start: int, end: int, raw_dir: Path
) -> pd.DataFrame:
    """Baixa a série em blocos e grava `raw_dir/bcb/serie=C/anos=AAAA-AAAA.parquet`."""
    target = raw_dir / "bcb" / f"serie={serie.codigo}"
    target.mkdir(parents=True, exist_ok=True)
    frames = []
    for first, last in year_chunks(start, end):
        rows = client.get_series(serie.codigo, date(first, 1, 1), date(last, 12, 31))
        logger.info("BCB SGS %s %s-%s: %s linhas", serie.codigo, first, last, len(rows))
        if not rows:
            continue
        df = pd.DataFrame(rows, dtype="string")
        df.to_parquet(target / f"anos={first}-{last}.parquet", index=False)
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def run(start: int, end: int, codigos: list[int], load: bool) -> dict[int, pd.DataFrame]:
    if start < MIN_YEAR:
        raise ValueError(f"start deve ser >= {MIN_YEAR} (primeiro ano completo em Real)")
    if start > end:
        raise ValueError("start não pode ser maior que end")
    unknown = set(codigos) - set(CATALOGO)
    if unknown:
        raise ValueError(f"séries desconhecidas: {sorted(unknown)}; opções: {sorted(CATALOGO)}")

    settings = get_settings()
    out = settings.processed_dir / "bcb"
    out.mkdir(parents=True, exist_ok=True)
    frames: dict[int, pd.DataFrame] = {}

    with BcbSgsClient() as client:
        for codigo in codigos:
            serie = CATALOGO[codigo]
            raw = ingest_raw(client, serie, start, end, settings.raw_dir)
            if raw.empty:
                logger.warning("Nenhum dado retornado pelo SGS para a série %s.", codigo)
                continue
            frames[codigo] = normalize_sgs(raw, serie)
            logger.info("BCB SGS %s normalizada: %s linhas", codigo, len(frames[codigo]))

    if not frames:
        return frames
    curated = pd.concat(frames.values(), ignore_index=True)
    curated.to_parquet(out / f"bcb_sgs_{start}_{end}.parquet", index=False)
    if load:
        logger.info("BCB SGS carregado no banco: %s linhas", load_bcb(get_engine(), curated))
    return frames


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestão de séries do Banco Central (SGS).")
    window = parser.add_mutually_exclusive_group()
    window.add_argument("--start", type=int, default=MIN_YEAR)
    window.add_argument("--last-years", type=int, help="só os N últimos anos até --end")
    parser.add_argument("--end", type=int, default=date.today().year)
    parser.add_argument(
        "--serie", nargs="+", type=int, choices=sorted(CATALOGO), default=sorted(CATALOGO)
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
    run(start, args.end, args.serie, load=not args.no_load)


if __name__ == "__main__":
    main()
