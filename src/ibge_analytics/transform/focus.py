from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Recorte:
    nome: str
    entidade: str
    campo_referencia: str  # coluna que identifica o período projetado
    primeiro_ano: int


RECORTES = {
    r.nome: r
    for r in (
        Recorte("anual", "ExpectativasMercadoAnuais", "DataReferencia", 1999),
        Recorte("mensal", "ExpectativaMercadoMensais", "DataReferencia", 2000),
        Recorte("trimestral", "ExpectativasMercadoTrimestrais", "DataReferencia", 2001),
        Recorte("selic", "ExpectativasMercadoSelic", "Reuniao", 2004),
    )
}
MIN_YEAR = min(r.primeiro_ano for r in RECORTES.values())
BASES_CALCULO = (0, 1)

KEY_COLUMNS = [
    "recorte",
    "indicador",
    "indicador_detalhe",
    "data",
    "data_referencia",
    "base_calculo",
]
VALUE_COLUMNS = ["media", "mediana", "desvio_padrao", "minimo", "maximo", "numero_respondentes"]
OUTPUT_COLUMNS = [*KEY_COLUMNS, *VALUE_COLUMNS]

_STATS = {
    "Media": "media",
    "Mediana": "mediana",
    "DesvioPadrao": "desvio_padrao",
    "Minimo": "minimo",
    "Maximo": "maximo",
}


def normalize_focus(raw: pd.DataFrame, recorte: Recorte) -> pd.DataFrame:
    """Converte as linhas do Olinda em uma tabela única para os quatro recortes do Focus."""
    required = {"Indicador", "Data", "baseCalculo", "numeroRespondentes", recorte.campo_referencia}
    missing = (required | set(_STATS)) - set(raw.columns)
    if missing:
        raise ValueError(f"Colunas ausentes na resposta do Olinda: {sorted(missing)}")

    detalhe = raw["IndicadorDetalhe"] if "IndicadorDetalhe" in raw.columns else ""
    out = pd.DataFrame(
        {
            "recorte": recorte.nome,
            "indicador": raw["Indicador"],
            "indicador_detalhe": pd.Series(detalhe, index=raw.index).fillna(""),
            "data": pd.to_datetime(raw["Data"], format="%Y-%m-%d"),
            "data_referencia": raw[recorte.campo_referencia],
            "base_calculo": raw["baseCalculo"].astype(int),
            **{col: pd.to_numeric(raw[src]) for src, col in _STATS.items()},
            "numero_respondentes": pd.to_numeric(raw["numeroRespondentes"]).astype("Int64"),
        }
    )
    if out.duplicated(KEY_COLUMNS).any():
        raise ValueError(f"Linhas duplicadas no recorte {recorte.nome}")
    return out[OUTPUT_COLUMNS].sort_values(KEY_COLUMNS).reset_index(drop=True)
