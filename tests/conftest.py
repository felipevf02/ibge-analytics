import pandas as pd
import pytest

HEADER = {
    "NC": "Nível Territorial (Código)",
    "V": "Valor",
    "D1C": "Unidade da Federação (Código)",
    "D2C": "Variável (Código)",
    "D3C": "Ano (Código)",
    "D4C": "Produto (Código)",
}


VARS = ["12606", "12607", "11601", "11602", "11603", "11604"]


def sidra_row(value: str, uf: str, variable: str, year: str, product: str) -> dict[str, str]:
    names = {"11": "Rondônia", "51": "Mato Grosso"}
    products = {"40124": "Soja (em grão)", "0": "Total"}
    return {
        "NC": "3",
        "NN": "Unidade da Federação",
        "MC": "1",
        "MN": "un",
        "V": value,
        "D1C": uf,
        "D1N": names[uf],
        "D2C": variable,
        "D2N": "var",
        "D3C": year,
        "D3N": year,
        "D4C": product,
        "D4N": products[product],
    }


def pimpf_row(
    value: str, uf: str, variable: str, month: str, category: str, *, level: str = "3"
) -> dict[str, str]:
    territories = {"35": "São Paulo", "13": "Amazonas"}
    categories = {"129314": "1 Indústria geral", "129315": "2 Indústrias extrativas"}
    return {
        "NC": level,
        "NN": "nível",
        "MC": "30",
        "MN": "un",
        "V": value,
        "D1C": uf,
        "D1N": territories[uf],
        "D2C": variable,
        "D2N": "var",
        "D3C": month,
        "D3N": month,
        "D4C": category,
        "D4N": categories[category],
    }


@pytest.fixture
def pimpf_rows() -> list[dict[str, str]]:
    return [
        pimpf_row("100.5", "35", "12606", "202301", "129314"),
        pimpf_row("99.1", "35", "12607", "202301", "129314"),
        pimpf_row("-", "35", "11601", "202301", "129314"),
        pimpf_row("2.5", "35", "11602", "202301", "129314"),
        pimpf_row("1.1", "35", "11603", "202301", "129314"),
        pimpf_row("0.9", "35", "11604", "202301", "129314"),
        *[pimpf_row("-", "35", v, "202302", "129314") for v in VARS],
        pimpf_row("...", "13", "12606", "202301", "129315"),
        pimpf_row("0", "13", "11602", "202301", "129315"),
    ]


@pytest.fixture
def pimpf_df(pimpf_rows: list[dict[str, str]]) -> pd.DataFrame:
    return pd.DataFrame(pimpf_rows, dtype="string")


@pytest.fixture
def raw_rows() -> list[dict[str, str]]:
    return [
        sidra_row("1000", "11", "214", "2023", "40124"),
        sidra_row("300", "11", "216", "2023", "40124"),
        sidra_row("-", "11", "8331", "2023", "40124"),
        sidra_row("..", "11", "112", "2023", "40124"),
        sidra_row("5000", "11", "215", "2023", "40124"),
        sidra_row("..", "11", "214", "2023", "0"),
        sidra_row("..", "11", "216", "2023", "0"),
        sidra_row("...", "11", "8331", "2023", "0"),
        sidra_row("X", "11", "112", "2023", "0"),
        sidra_row("9", "11", "215", "2023", "0"),
        sidra_row("2000", "51", "214", "2023", "40124"),
    ]


@pytest.fixture
def raw_df(raw_rows: list[dict[str, str]]) -> pd.DataFrame:
    return pd.DataFrame(raw_rows, dtype="string")
