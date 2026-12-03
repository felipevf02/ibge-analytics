import pandas as pd

PAM_TABLE = 5457
PAM_CLASSIFICATION = 782
MIN_YEAR = 1994  # antes disso o valor da produção está em moedas anteriores ao Real

VARIABLE_COLUMNS = {
    "8331": "area_plantada_ha",
    "216": "area_colhida_ha",
    "214": "quantidade_produzida_t",
    "112": "rendimento_medio_kg_ha",
    "215": "valor_producao_mil_reais",
}
VALUE_COLUMNS = list(VARIABLE_COLUMNS.values())
KEY_COLUMNS = ["nivel_territorial", "territorio_codigo", "produto_codigo", "ano"]
OUTPUT_COLUMNS = [*KEY_COLUMNS, "territorio_nome", "produto_nome", *VALUE_COLUMNS]

_RAW_COLUMNS = {"NC", "V", "D1C", "D1N", "D2C", "D3C", "D4C", "D4N"}


def _parse_value(raw: str) -> float | None:
    # Convenção do IBGE: "-" é zero real; "..", "..." e "X" são ausência de dado.
    if raw == "-":
        return 0.0
    try:
        return float(raw)
    except ValueError:
        return None


def normalize_pam(raw: pd.DataFrame) -> pd.DataFrame:
    """Converte linhas brutas do SIDRA (uma por variável) em uma por território/produto/ano."""
    missing = _RAW_COLUMNS - set(raw.columns)
    if missing:
        raise ValueError(f"Colunas ausentes na resposta do SIDRA: {sorted(missing)}")

    unknown = set(raw["D2C"]) - set(VARIABLE_COLUMNS)
    if unknown:
        raise ValueError(f"Variáveis inesperadas na resposta do SIDRA: {sorted(unknown)}")

    long = pd.DataFrame(
        {
            "nivel_territorial": raw["NC"].astype(int),
            "territorio_codigo": raw["D1C"],
            "produto_codigo": raw["D4C"],
            "ano": raw["D3C"].astype(int),
            "variavel": raw["D2C"].map(VARIABLE_COLUMNS),
            "valor": [_parse_value(v) for v in raw["V"]],
        }
    )
    wide = (
        long.set_index([*KEY_COLUMNS, "variavel"])["valor"]
        .unstack("variavel")
        .reindex(columns=VALUE_COLUMNS)
        .astype("float64")
    )
    wide = wide[wide.notna().any(axis=1)].reset_index()

    names = raw.drop_duplicates(["D1C", "D4C"]).set_index(["D1C", "D4C"])[["D1N", "D4N"]]
    keys = pd.MultiIndex.from_frame(wide[["territorio_codigo", "produto_codigo"]])
    looked_up = names.loc[keys]
    wide["territorio_nome"] = looked_up["D1N"].to_numpy()
    wide["produto_nome"] = looked_up["D4N"].to_numpy()

    return wide[OUTPUT_COLUMNS].sort_values(KEY_COLUMNS).reset_index(drop=True)
