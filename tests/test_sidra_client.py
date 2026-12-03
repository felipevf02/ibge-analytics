import httpx
import respx

from ibge_analytics.clients.sidra import SIDRA_BASE_URL, SidraClient


@respx.mock
def test_get_table_builds_url_and_drops_header() -> None:
    route = respx.get(
        f"{SIDRA_BASE_URL}/values/t/5457/n3/all/v/214,216/p/2023/c782/all",
        params={"formato": "json"},
    ).mock(return_value=httpx.Response(200, json=[{"V": "Valor"}, {"V": "10"}, {"V": "20"}]))

    with SidraClient() as client:
        rows = client.get_table(5457, 3, [214, 216], "2023", 782)

    assert route.called
    assert rows == [{"V": "10"}, {"V": "20"}]
