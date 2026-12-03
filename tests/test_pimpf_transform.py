import pandas as pd
import pytest

from ibge_analytics.transform.pimpf import OUTPUT_COLUMNS, normalize_pimpf


def test_pivots_one_row_per_territory_category_month(pimpf_df: pd.DataFrame) -> None:
    out = normalize_pimpf(pimpf_df, "atividades")

    assert list(out.columns) == OUTPUT_COLUMNS
    sp = out[out["territorio_codigo"] == "35"].iloc[0]
    assert sp["recorte"] == "atividades"
    assert sp["mes"] == pd.Timestamp("2023-01-01")
    assert sp["indice_base_2022"] == 100.5
    assert sp["indice_dessazonalizado"] == 99.1
    assert sp["var_anual_pct"] == 2.5
    assert sp["var_acumulada_12m_pct"] == 0.9
    assert sp["territorio_nome"] == "São Paulo"
    assert sp["categoria_nome"] == "1 Indústria geral"


def test_dash_is_null_not_zero(pimpf_df: pd.DataFrame) -> None:
    out = normalize_pimpf(pimpf_df, "atividades")
    sp = out[out["territorio_codigo"] == "35"].iloc[0]
    assert pd.isna(sp["var_mensal_dessazonalizada_pct"])


def test_real_zero_is_kept_and_markers_are_null(pimpf_df: pd.DataFrame) -> None:
    out = normalize_pimpf(pimpf_df, "atividades")
    am = out[out["territorio_codigo"] == "13"].iloc[0]
    assert am["var_anual_pct"] == 0
    assert pd.isna(am["indice_base_2022"])


def test_rows_with_no_data_at_all_are_dropped(pimpf_df: pd.DataFrame) -> None:
    out = normalize_pimpf(pimpf_df, "atividades")
    assert len(out) == 2
    assert pd.Timestamp("2023-02-01") not in set(out["mes"])


def test_unexpected_variable_fails(pimpf_df: pd.DataFrame) -> None:
    pimpf_df.loc[0, "D2C"] = "999"
    with pytest.raises(ValueError, match="Variáveis inesperadas"):
        normalize_pimpf(pimpf_df, "atividades")


def test_missing_columns_fail() -> None:
    with pytest.raises(ValueError, match="Colunas ausentes"):
        normalize_pimpf(pd.DataFrame({"V": ["1"]}), "atividades")
