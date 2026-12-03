import pandas as pd
import sqlalchemy as sa
from sqlalchemy import Engine

from ibge_analytics.transform.focus import OUTPUT_COLUMNS

metadata = sa.MetaData()

bcb_focus = sa.Table(
    "bcb_focus",
    metadata,
    sa.Column("recorte", sa.String(12), primary_key=True),
    sa.Column("indicador", sa.String(80), primary_key=True),
    sa.Column("indicador_detalhe", sa.String(40), primary_key=True),
    sa.Column("data", sa.Date, primary_key=True),
    sa.Column("data_referencia", sa.String(12), primary_key=True),
    sa.Column("base_calculo", sa.SmallInteger, primary_key=True),
    sa.Column("media", sa.Float),
    sa.Column("mediana", sa.Float),
    sa.Column("desvio_padrao", sa.Float),
    sa.Column("minimo", sa.Float),
    sa.Column("maximo", sa.Float),
    sa.Column("numero_respondentes", sa.Integer),
)

assert [c.name for c in bcb_focus.columns] == OUTPUT_COLUMNS


def load_focus(engine: Engine, df: pd.DataFrame) -> int:
    """Substitui, por (recorte, base de cálculo), as datas entre a primeira e a última de `df`.

    Idempotente, e absorve correções que o BCB faça em pesquisas recentes.
    """
    metadata.create_all(engine)
    if df.empty:
        return 0

    values = df[OUTPUT_COLUMNS]
    frame = values.astype(object).where(values.notna(), None)
    frame["data"] = df["data"].dt.date
    records = [{str(k): v for k, v in row.items()} for row in frame.to_dict("records")]

    scopes = (
        df.groupby(["recorte", "base_calculo"])["data"]
        .agg(inicio="min", fim="max")
        .reset_index()
        .itertuples(index=False)
    )
    with engine.begin() as conn:
        for recorte, base, inicio, fim in scopes:
            conn.execute(
                sa.delete(bcb_focus).where(
                    bcb_focus.c.recorte == recorte,
                    bcb_focus.c.base_calculo == int(base),
                    bcb_focus.c.data.between(inicio.date(), fim.date()),
                )
            )
        conn.execute(sa.insert(bcb_focus), records)
    return len(records)
