from datetime import date

import httpx
import respx

from ibge_analytics.clients.bcb import BCB_BASE_URL, BcbSgsClient


@respx.mock
def test_get_series_sends_brazilian_date_format() -> None:
    route = respx.get(
        f"{BCB_BASE_URL}/dados/serie/bcdata.sgs.432/dados",
        params={"formato": "json", "dataInicial": "01/01/2020", "dataFinal": "31/12/2029"},
    ).mock(return_value=httpx.Response(200, json=[{"data": "02/01/2020", "valor": "4.50"}]))

    with BcbSgsClient() as client:
        rows = client.get_series(432, date(2020, 1, 1), date(2029, 12, 31))

    assert route.called
    assert rows == [{"data": "02/01/2020", "valor": "4.50"}]
