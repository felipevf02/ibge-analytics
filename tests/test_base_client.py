import httpx
import pytest
import respx

from ibge_analytics.clients.base import BaseClient

BASE = "https://api.example.com"


@respx.mock
def test_get_json_returns_payload() -> None:
    respx.get(f"{BASE}/dados").mock(return_value=httpx.Response(200, json={"ok": True}))
    with BaseClient(BASE) as client:
        assert client.get_json("/dados") == {"ok": True}


@respx.mock
def test_get_json_retries_on_server_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda _: None)
    route = respx.get(f"{BASE}/dados").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=[1])]
    )
    with BaseClient(BASE) as client:
        assert client.get_json("/dados") == [1]
    assert route.call_count == 2


@respx.mock
def test_get_json_does_not_retry_client_error() -> None:
    route = respx.get(f"{BASE}/dados").mock(return_value=httpx.Response(404))
    with BaseClient(BASE) as client, pytest.raises(httpx.HTTPStatusError):
        client.get_json("/dados")
    assert route.call_count == 1
