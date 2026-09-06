"""Simple HTTP client factory — no custom transport or retry logic."""

import httpx

DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3


def get_retry_client(
    timeout: int = DEFAULT_TIMEOUT,
    service: str | None = None,
) -> httpx.Client:
    """Create an httpx.Client with basic retry transport.

    The 'service' parameter is kept for backward compatibility
    but does not affect behavior — all services use the same config.
    """
    return httpx.Client(
        transport=httpx.HTTPTransport(retries=MAX_RETRIES),
        timeout=timeout,
    )
