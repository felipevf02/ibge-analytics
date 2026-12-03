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
