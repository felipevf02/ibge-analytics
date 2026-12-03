from typing import Any
from urllib.parse import quote

import httpx

from ibge_analytics.clients.base import BaseClient

FOCUS_BASE_URL = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata"
MAX_ROWS = 100_000  # teto do Olinda por consulta; acima disso a resposta seria truncada


class TruncatedResponseError(Exception):
    """A consulta atingiu o teto de linhas do Olinda, então podem faltar dados."""


class FocusClient(BaseClient):
    """Cliente das expectativas de mercado do Boletim Focus (Olinda/OData do Banco Central)."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        super().__init__(FOCUS_BASE_URL, client)

    def get_rows(self, entity: str, odata_filter: str) -> list[dict[str, Any]]:
        # O Olinda recusa "+" como espaço, que é o que o httpx geraria a partir de `params`.
        query = (
            f"$format=json&$top={MAX_ROWS}&$orderby=Data&$filter={quote(odata_filter, safe="'(),")}"
        )
        payload = self.get_json(f"/{entity}?{query}")
        rows: list[dict[str, Any]] = payload["value"]
        if len(rows) >= MAX_ROWS:
            raise TruncatedResponseError(
                f"{entity}: {len(rows)} linhas atingem o teto de {MAX_ROWS}; use um filtro menor"
            )
        return rows
