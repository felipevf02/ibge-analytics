import pandas as pd
import pytest

from ibge_analytics.transform.pam import OUTPUT_COLUMNS, normalize_pam


def test_pivots_one_row_per_territory_product_year(raw_df: pd.DataFrame) -> None:
    out = normalize_pam(raw_df)

    assert list(out.columns) == OUTPUT_COLUMNS
    assert len(out) == 3

    ro_soja = out[(out["territorio_codigo"] == "11") & (out["produto_codigo"] == "40124")].iloc[0]
    assert ro_soja["quantidade_produzida_t"] == 1000
    assert ro_soja["area_colhida_ha"] == 300
    assert ro_soja["valor_producao_mil_reais"] == 5000
    assert ro_soja["produto_nome"] == "Soja (em grão)"
    assert ro_soja["territorio_nome"] == "Rondônia"


def test_dash_is_zero_and_other_markers_are_null(raw_df: pd.DataFrame) -> None:
    out = normalize_pam(raw_df)
    ro_soja = out[(out["territorio_codigo"] == "11") & (out["produto_codigo"] == "40124")].iloc[0]

    assert ro_soja["area_plantada_ha"] == 0
    assert pd.isna(ro_soja["rendimento_medio_kg_ha"])


def test_rows_with_no_data_at_all_are_dropped(raw_df: pd.DataFrame) -> None:
    raw_df.loc[raw_df["D4C"] == "0", "V"] = ".."
    out = normalize_pam(raw_df)
    assert "0" not in set(out["produto_codigo"])


def test_unexpected_variable_fails(raw_df: pd.DataFrame) -> None:
    raw_df.loc[0, "D2C"] = "999"
    with pytest.raises(ValueError, match="Variáveis inesperadas"):
        normalize_pam(raw_df)


def test_missing_columns_fail() -> None:
    with pytest.raises(ValueError, match="Colunas ausentes"):
        normalize_pam(pd.DataFrame({"V": ["1"]}))
