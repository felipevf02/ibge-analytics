from collections.abc import Sequence

import httpx

from ibge_analytics.clients.base import BaseClient

SIDRA_BASE_URL = "https://apisidra.ibge.gov.br"


class SidraClient(BaseClient):
    """Cliente da API de valores do SIDRA (apisidra.ibge.gov.br)."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        super().__init__(SIDRA_BASE_URL, client)

    def get_table(
        self,
        table: int,
        level: int,
        variables: Sequence[int],
        period: str,
        classification: int,
    ) -> list[dict[str, str]]:
        """Retorna as linhas de dados de uma tabela, sem a linha de cabeçalho do SIDRA."""
        path = (
            f"/values/t/{table}/n{level}/all"
            f"/v/{','.join(str(v) for v in variables)}"
            f"/p/{period}/c{classification}/all"
        )
        data: list[dict[str, str]] = self.get_json(path, params={"formato": "json"})
        return data[1:]
