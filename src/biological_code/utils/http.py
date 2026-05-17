"""HTTP client with exponential backoff retry for biological database APIs."""

import time
from typing import Any

import httpx

from biological_code.exceptions import ToolError, ToolRateLimitError, ToolTimeoutError


DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3
BACKOFF_BASE = 1.0  # seconds


def get_retry_client(timeout: int = DEFAULT_TIMEOUT) -> httpx.Client:
    """Create an httpx.Client with built-in retry transport.

    Returns a standard httpx.Client — use it like normal,
    but transient failures (429, 500, 502, 503, 504, timeout)
    are automatically retried with exponential backoff.
    """
    transport = RetryTransport(timeout=timeout)
    return httpx.Client(transport=transport, timeout=timeout)


class RetryTransport(httpx.BaseTransport):
    """httpx transport wrapper that retries transient failures."""

    def __init__(self, timeout: int = DEFAULT_TIMEOUT) -> None:
        self._inner = httpx.HTTPTransport()
        self._timeout = timeout

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Send request with retry logic."""
        last_exc: Exception | None = None

        for attempt in range(MAX_RETRIES + 1):
            try:
                response = self._inner.handle_request(request)

                # Retry on server errors and rate limits
                if response.status_code == 429:
                    retry_after = _parse_retry_after(response)
                    if attempt < MAX_RETRIES:
                        time.sleep(retry_after)
                        continue
                    raise ToolRateLimitError(
                        _tool_name_from_url(str(request.url)),
                        "Rate limit exceeded after retries",
                    )

                if response.status_code >= 500 and attempt < MAX_RETRIES:
                    time.sleep(_backoff_delay(attempt))
                    continue

                return response

            except httpx.TimeoutException as e:
                last_exc = e
                if attempt < MAX_RETRIES:
                    time.sleep(_backoff_delay(attempt))
                    continue
                raise ToolTimeoutError(
                    _tool_name_from_url(str(request.url)),
                    f"Request timed out after {MAX_RETRIES + 1} attempts",
                ) from e

            except httpx.NetworkError as e:
                last_exc = e
                if attempt < MAX_RETRIES:
                    time.sleep(_backoff_delay(attempt))
                    continue
                raise ToolError(
                    _tool_name_from_url(str(request.url)),
                    f"Network error after {MAX_RETRIES + 1} attempts: {e}",
                ) from e

        # Should not reach here, but just in case
        raise ToolError(
            _tool_name_from_url(str(request.url)),
            "Request failed after all retries",
        )


def aretry_request(
    method: str,
    url: str,
    *,
    timeout: int = DEFAULT_TIMEOUT,
    **kwargs: Any,
) -> httpx.Response:
    """Standalone retry request function (not using client instance).

    Convenience wrapper for one-off requests that need retry logic.
    """
    with get_retry_client(timeout=timeout) as client:
        response = client.request(method, url, **kwargs)
        response.raise_for_status()
        return response


def _backoff_delay(attempt: int) -> float:
    """Calculate exponential backoff delay with jitter."""
    import random
    delay = BACKOFF_BASE * (2 ** attempt)
    jitter = random.uniform(0, delay * 0.3)
    return delay + jitter


def _parse_retry_after(response: httpx.Response) -> float:
    """Parse Retry-After header, default to 1s if missing."""
    retry_after = response.headers.get("Retry-After")
    if retry_after:
        try:
            return float(retry_after)
        except ValueError:
            pass
    return 1.0


def _tool_name_from_url(url: str) -> str:
    """Extract a human-readable tool name from URL for error messages."""
    if "ncbi" in url:
        return "ncbi"
    if "uniprot" in url:
        return "uniprot"
    if "alphafold" in url:
        return "alphafold"
    if "kegg" in url:
        return "kegg"
    return "http_request"
