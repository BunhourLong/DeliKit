"""Paginated fetch with retries, using only the Python standard library."""

import json


class FetchError(Exception):
    """Raised when paginated fetching fails.

    ``status`` is the status of the last response received for the page that
    failed (200 for a bad body), or ``None`` when that page's last attempt
    raised ``ConnectionError``. For a pagination loop or the page limit it is
    ``None``.
    """

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


_ASCII_DIGITS = frozenset("0123456789")


def _retry_after_seconds(headers):
    """Return the Retry-After value as an int, or None if not usable."""
    for name, value in headers.items():
        if name.lower() == "retry-after":
            if isinstance(value, str) and value and all(c in _ASCII_DIGITS for c in value):
                return int(value)
            return None
    return None


def _is_retryable(status):
    return status == 429 or 500 <= status <= 599


def _parse_page(body):
    """Validate a 200 body; return its items and next URL."""
    try:
        data = json.loads(body)
    except ValueError:
        raise FetchError("200 body is not valid JSON", 200) from None
    if not isinstance(data, dict):
        raise FetchError("200 body is not a JSON object", 200)
    if "items" not in data or not isinstance(data["items"], list):
        raise FetchError("200 body has no \"items\" list", 200)
    if "next" in data:
        next_url = data["next"]
        if next_url is not None and not isinstance(next_url, str):
            raise FetchError("\"next\" is neither a string nor null", 200)
    else:
        next_url = None
    return data["items"], next_url


def fetch_all(get, url, *, sleep, max_retries=3, base_delay=1.0, max_pages=100):
    """Collect every item of a paginated JSON API into one list.

    ``get(url)`` returns ``(status, headers, body)`` and may raise
    ``ConnectionError``. ``sleep(seconds)`` is called between retries; the
    delay is ``base_delay * 2 ** (n - 1)`` before retry ``n`` of a page, or the
    response's integer ``Retry-After`` value when it has one.
    """
    collected = []
    requested = set()
    current = url
    fetched = 0

    while True:
        if current in requested:
            raise FetchError(f"pagination loop at {current!r}", None)
        if fetched >= max_pages:
            raise FetchError(f"page limit of {max_pages} reached", None)
        requested.add(current)

        status = None
        headers = {}
        last_error = None
        for retry in range(max_retries + 1):
            try:
                status, headers, body = get(current)
            except ConnectionError as exc:
                status = None
                headers = {}
                last_error = exc
            else:
                if status == 200:
                    break
                if not _is_retryable(status):
                    raise FetchError(f"unexpected status {status}", status)
                last_error = None
            # A retryable failure. Sleep before the next attempt, but never
            # after the last one.
            if retry == max_retries:
                raise FetchError(
                    f"giving up after {max_retries + 1} attempts",
                    status,
                )
            delay = base_delay * 2 ** retry
            retry_after = _retry_after_seconds(headers)
            sleep(retry_after if retry_after is not None else delay)

        fetched += 1
        items, next_url = _parse_page(body)
        collected.extend(items)
        if next_url is None or next_url == "":
            return collected
        current = next_url
