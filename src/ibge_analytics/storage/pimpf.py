import pandas as pd
import sqlalchemy as sa
from sqlalchemy import Engine

from ibge_analytics.transform.pimpf import OUTPUT_COLUMNS

metadata = sa.MetaData()

pimpf_producao_industrial = sa.Table(
    "pimpf_producao_industrial",
    metadata,
    sa.Column("recorte", sa.String(20), primary_key=True),
    sa.Column("nivel_territorial", sa.SmallInteger, primary_key=True),
    sa.Column("territorio_codigo", sa.String(12), primary_key=True),
    sa.Column("categoria_codigo", sa.String(12), primary_key=True),
    sa.Column("mes", sa.Date, primary_key=True),
    sa.Column("territorio_nome", sa.String(120), nullable=False),
    sa.Column("categoria_nome", sa.String(200), nullable=False),
    sa.Column("indice_base_2022", sa.Float),
    sa.Column("indice_dessazonalizado", sa.Float),
    sa.Column("var_mensal_dessazonalizada_pct", sa.Float),
    sa.Column("var_anual_pct", sa.Float),
    sa.Column("var_acumulada_ano_pct", sa.Float),
    sa.Column("var_acumulada_12m_pct", sa.Float),
)

assert [c.name for c in pimpf_producao_industrial.columns] == OUTPUT_COLUMNS


def load_pimpf(engine: Engine, df: pd.DataFrame) -> int:
    """Substitui, para cada (recorte, nível), os meses entre o primeiro e o último de `df`.

    Idempotente, e absorve as revisões que o IBGE faz nos meses recentes.
    """
    metadata.create_all(engine)
    if df.empty:
        return 0

    values = df[OUTPUT_COLUMNS]
    frame = values.astype(object).where(values.notna(), None)
    frame["mes"] = df["mes"].dt.date
    records = [{str(k): v for k, v in row.items()} for row in frame.to_dict("records")]

    scopes = (
        df.groupby(["recorte", "nivel_territorial"])["mes"]
        .agg(inicio="min", fim="max")
        .reset_index()
        .itertuples(index=False)
    )
    table = pimpf_producao_industrial
    with engine.begin() as conn:
        for recorte, nivel, inicio, fim in scopes:
            conn.execute(
                sa.delete(table).where(
                    table.c.recorte == recorte,
                    table.c.nivel_territorial == int(nivel),
                    table.c.mes.between(inicio.date(), fim.date()),
                )
            )
        conn.execute(sa.insert(table), records)
    return len(records)
