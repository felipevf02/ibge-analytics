from dataclasses import dataclass

import pandas as pd

MIN_YEAR = 2002


@dataclass(frozen=True)
class Recorte:
    nome: str
    tabela: int
    classificacao: int
    niveis: tuple[int, ...]


RECORTES = {
    r.nome: r
    for r in (
        Recorte("atividades", tabela=8888, classificacao=544, niveis=(1, 2, 3)),
        Recorte("categorias", tabela=8887, classificacao=543, niveis=(1,)),
    )
}

VARIABLE_COLUMNS = {
    "12606": "indice_base_2022",
    "12607": "indice_dessazonalizado",
    "11601": "var_mensal_dessazonalizada_pct",
    "11602": "var_anual_pct",
    "11603": "var_acumulada_ano_pct",
    "11604": "var_acumulada_12m_pct",
}
VALUE_COLUMNS = list(VARIABLE_COLUMNS.values())
KEY_COLUMNS = ["recorte", "nivel_territorial", "territorio_codigo", "categoria_codigo", "mes"]
OUTPUT_COLUMNS = [*KEY_COLUMNS, "territorio_nome", "categoria_nome", *VALUE_COLUMNS]

_RAW_COLUMNS = {"NC", "V", "D1C", "D1N", "D2C", "D3C", "D4C", "D4N"}


def normalize_pimpf(raw: pd.DataFrame, recorte: str) -> pd.DataFrame:
    """Converte linhas brutas do SIDRA (uma por variável) em uma por território/categoria/mês."""
    missing = _RAW_COLUMNS - set(raw.columns)
    if missing:
        raise ValueError(f"Colunas ausentes na resposta do SIDRA: {sorted(missing)}")

    unknown = set(raw["D2C"]) - set(VARIABLE_COLUMNS)
    if unknown:
        raise ValueError(f"Variáveis inesperadas na resposta do SIDRA: {sorted(unknown)}")

    # Em número-índice e variações, "-" marca território/atividade não coberto (não é zero).
    long = pd.DataFrame(
        {
            "recorte": recorte,
            "nivel_territorial": raw["NC"].astype(int),
            "territorio_codigo": raw["D1C"],
            "categoria_codigo": raw["D4C"],
            "mes": pd.to_datetime(raw["D3C"], format="%Y%m"),
            "variavel": raw["D2C"].map(VARIABLE_COLUMNS),
            "valor": pd.to_numeric(raw["V"], errors="coerce"),
        }
    )
    wide = (
        long.set_index([*KEY_COLUMNS, "variavel"])["valor"]
        .unstack("variavel")
        .reindex(columns=VALUE_COLUMNS)
        .astype("float64")
    )
    wide = wide[wide.notna().any(axis=1)].reset_index()

    territorios = raw.drop_duplicates("D1C").set_index("D1C")["D1N"]
    categorias = raw.drop_duplicates("D4C").set_index("D4C")["D4N"]
    wide["territorio_nome"] = wide["territorio_codigo"].map(territorios)
    wide["categoria_nome"] = wide["categoria_codigo"].map(categorias)

    return wide[OUTPUT_COLUMNS].sort_values(KEY_COLUMNS).reset_index(drop=True)
