from dataclasses import dataclass

import pandas as pd

MIN_YEAR = 1995  # primeiro ano completo em Real; o câmbio de jan-jun/1994 está em cruzeiros reais


@dataclass(frozen=True)
class SgsSerie:
    codigo: int
    nome: str
    periodicidade: str
    unidade: str


CATALOGO = {
    s.codigo: s
    for s in (
        SgsSerie(432, "Meta Selic", "diária", "% a.a."),
        SgsSerie(11, "Selic (taxa over diária)", "diária", "% a.d."),
        SgsSerie(4390, "Selic acumulada no mês", "mensal", "% a.m."),
        SgsSerie(433, "IPCA (variação mensal)", "mensal", "%"),
        SgsSerie(189, "IGP-M (variação mensal)", "mensal", "%"),
        SgsSerie(1, "Dólar (venda, taxa livre)", "diária", "R$/US$"),
        SgsSerie(24363, "IBC-Br (sem ajuste sazonal)", "mensal", "índice"),
        SgsSerie(24364, "IBC-Br (com ajuste sazonal)", "mensal", "índice"),
    )
}

KEY_COLUMNS = ["serie_codigo", "data"]
OUTPUT_COLUMNS = [*KEY_COLUMNS, "serie_nome", "periodicidade", "unidade", "valor"]


def normalize_sgs(raw: pd.DataFrame, serie: SgsSerie) -> pd.DataFrame:
    """Converte as linhas brutas de uma série (data dd/mm/aaaa, valor em texto)."""
    missing = {"data", "valor"} - set(raw.columns)
    if missing:
        raise ValueError(f"Colunas ausentes na resposta do SGS: {sorted(missing)}")

    out = pd.DataFrame(
        {
            "serie_codigo": serie.codigo,
            "data": pd.to_datetime(raw["data"], format="%d/%m/%Y"),
            "serie_nome": serie.nome,
            "periodicidade": serie.periodicidade,
            "unidade": serie.unidade,
            "valor": pd.to_numeric(raw["valor"], errors="coerce"),
        }
    )
    out = out.dropna(subset=["valor"])
    if out.duplicated(KEY_COLUMNS).any():
        raise ValueError(f"Datas duplicadas na série {serie.codigo}")
    return out[OUTPUT_COLUMNS].sort_values(KEY_COLUMNS).reset_index(drop=True)
