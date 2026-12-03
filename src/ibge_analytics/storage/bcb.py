import pandas as pd
import sqlalchemy as sa
from sqlalchemy import Engine

from ibge_analytics.transform.bcb import OUTPUT_COLUMNS

metadata = sa.MetaData()

bcb_sgs = sa.Table(
    "bcb_sgs",
    metadata,
    sa.Column("serie_codigo", sa.Integer, primary_key=True),
    sa.Column("data", sa.Date, primary_key=True),
    sa.Column("serie_nome", sa.String(120), nullable=False),
    sa.Column("periodicidade", sa.String(12), nullable=False),
    sa.Column("unidade", sa.String(40), nullable=False),
    sa.Column("valor", sa.Float, nullable=False),
)

assert [c.name for c in bcb_sgs.columns] == OUTPUT_COLUMNS


def load_bcb(engine: Engine, df: pd.DataFrame) -> int:
    """Substitui, para cada série, as datas entre a primeira e a última de `df`.

    Idempotente, e absorve revisões de valores recentes (ex.: IBC-Br, acumulado do mês).
    """
    metadata.create_all(engine)
    if df.empty:
        return 0

    frame = df[OUTPUT_COLUMNS].astype(object)
    frame["data"] = df["data"].dt.date
    records = [{str(k): v for k, v in row.items()} for row in frame.to_dict("records")]

    scopes = (
        df.groupby("serie_codigo")["data"]
        .agg(inicio="min", fim="max")
        .reset_index()
        .itertuples(index=False)
    )
    with engine.begin() as conn:
        for codigo, inicio, fim in scopes:
            conn.execute(
                sa.delete(bcb_sgs).where(
                    bcb_sgs.c.serie_codigo == int(codigo),
                    bcb_sgs.c.data.between(inicio.date(), fim.date()),
                )
            )
        conn.execute(sa.insert(bcb_sgs), records)
    return len(records)
