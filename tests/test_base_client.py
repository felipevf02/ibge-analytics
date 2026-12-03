import httpx
import pytest
import respx

from ibge_analytics.clients.base import BaseClient, InvalidResponseError
from ibge_analytics.config import get_settings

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
def test_get_json_retries_when_body_is_not_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda _: None)
    route = respx.get(f"{BASE}/dados").mock(
        side_effect=[httpx.Response(200, text=""), httpx.Response(200, json={"ok": True})]
    )
    with BaseClient(BASE) as client:
        assert client.get_json("/dados") == {"ok": True}
    assert route.call_count == 2


@respx.mock
def test_get_json_gives_up_after_max_retries_on_invalid_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda _: None)
    monkeypatch.setenv("HTTP_MAX_RETRIES", "2")
    get_settings.cache_clear()
    route = respx.get(f"{BASE}/dados").mock(return_value=httpx.Response(200, text="<html>"))
    try:
        with BaseClient(BASE) as client, pytest.raises(InvalidResponseError):
            client.get_json("/dados")
    finally:
        get_settings.cache_clear()
    assert route.call_count == 3


@respx.mock
def test_get_json_does_not_retry_client_error() -> None:
    route = respx.get(f"{BASE}/dados").mock(return_value=httpx.Response(404))
    with BaseClient(BASE) as client, pytest.raises(httpx.HTTPStatusError):
        client.get_json("/dados")
    assert route.call_count == 1
