import pandas as pd
import sqlalchemy as sa
from sqlalchemy import Engine

from ibge_analytics.transform.pam import KEY_COLUMNS, OUTPUT_COLUMNS

metadata = sa.MetaData()

pam_lavouras = sa.Table(
    "pam_lavouras",
    metadata,
    sa.Column("nivel_territorial", sa.SmallInteger, primary_key=True),
    sa.Column("territorio_codigo", sa.String(12), primary_key=True),
    sa.Column("produto_codigo", sa.String(12), primary_key=True),
    sa.Column("ano", sa.SmallInteger, primary_key=True),
    sa.Column("territorio_nome", sa.String(120), nullable=False),
    sa.Column("produto_nome", sa.String(160), nullable=False),
    sa.Column("area_plantada_ha", sa.Float),
    sa.Column("area_colhida_ha", sa.Float),
    sa.Column("quantidade_produzida_t", sa.Float),
    sa.Column("rendimento_medio_kg_ha", sa.Float),
    sa.Column("valor_producao_mil_reais", sa.Float),
)

assert [c.name for c in pam_lavouras.columns] == OUTPUT_COLUMNS


def load_pam(engine: Engine, df: pd.DataFrame) -> int:
    """Substitui no banco os registros de cada (nível territorial, ano) presentes em `df`.

    Idempotente: reexecutar com os mesmos dados não duplica linhas.
    """
    metadata.create_all(engine)
    if df.empty:
        return 0

    frame = df[OUTPUT_COLUMNS].astype(object).where(df[OUTPUT_COLUMNS].notna(), None)
    records = [{str(k): v for k, v in row.items()} for row in frame.to_dict("records")]
    scopes = df[["nivel_territorial", "ano"]].drop_duplicates().itertuples(index=False)

    with engine.begin() as conn:
        for nivel, ano in scopes:
            conn.execute(
                sa.delete(pam_lavouras).where(
                    pam_lavouras.c.nivel_territorial == int(nivel),
                    pam_lavouras.c.ano == int(ano),
                )
            )
        conn.execute(sa.insert(pam_lavouras), records)
    return len(records)


__all__ = ["KEY_COLUMNS", "load_pam", "pam_lavouras"]
