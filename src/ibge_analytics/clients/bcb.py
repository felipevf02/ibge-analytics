from datetime import date

import httpx

from ibge_analytics.clients.base import BaseClient

BCB_BASE_URL = "https://api.bcb.gov.br"


class BcbSgsClient(BaseClient):
    """Cliente do SGS, o Sistema Gerenciador de Séries Temporais do Banco Central."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        super().__init__(BCB_BASE_URL, client)

    def get_series(self, code: int, start: date, end: date) -> list[dict[str, str]]:
        """Valores da série entre as datas (séries diárias: no máximo 10 anos por consulta)."""
        data: list[dict[str, str]] = self.get_json(
            f"/dados/serie/bcdata.sgs.{code}/dados",
            params={
                "formato": "json",
                "dataInicial": start.strftime("%d/%m/%Y"),
                "dataFinal": end.strftime("%d/%m/%Y"),
            },
        )
        return data
