import logging
from typing import Any, Self

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from ibge_analytics.config import get_settings

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class InvalidResponseError(Exception):
    """Resposta 2xx cujo corpo não é JSON (ex.: página de erro de um gateway)."""


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in _RETRYABLE_STATUS
    return isinstance(exc, httpx.TransportError | InvalidResponseError)


class BaseClient:
    """Cliente HTTP base com timeout, retry e backoff exponencial."""

    def __init__(self, base_url: str, client: httpx.Client | None = None) -> None:
        settings = get_settings()
        self._max_retries = settings.http_max_retries
        self._client = client or httpx.Client(
            base_url=base_url,
            timeout=settings.http_timeout_seconds,
            headers={"User-Agent": "ibge-analytics/0.1"},
        )

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        @retry(
            retry=retry_if_exception(_is_retryable),
            stop=stop_after_attempt(self._max_retries + 1),
            wait=wait_exponential(multiplier=1, max=30),
            reraise=True,
        )
        def _request() -> Any:
            response = self._client.get(path, params=params)
            response.raise_for_status()
            try:
                return response.json()
            except ValueError as exc:
                raise InvalidResponseError(f"corpo não é JSON em {path}") from exc

        return _request()

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
