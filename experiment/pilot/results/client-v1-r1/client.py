import json


class FetchError(Exception):
    """Raised when paginated fetching fails.

    ``status`` is the status of the last response received for the page that
    failed (200 for a bad body), or ``None`` when that page's last attempt
    raised ``ConnectionError``, or for a pagination loop or the page limit.
    """

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


_ASCII_DIGITS = frozenset("0123456789")


def _get_header(headers, name):
    """Look up a header case-insensitively; returns None if absent."""
    lowered = name.lower()
    for key, value in headers.items():
        if key.lower() == lowered:
            return value
    return None


def _retry_after_seconds(value):
    """Parse a Retry-After value: its int value if it consists only of ASCII
    digits 0-9, else None (ignored)."""
    if value is not None and value != "" and all(c in _ASCII_DIGITS for c in value):
        return int(value)
    return None


def _parse_page(url, body):
    """Validate a 200 body; return (items, next_url_or_None).

    Raises FetchError with status 200 (never retried) on a bad body.
    """
    try:
        data = json.loads(body)
    except (ValueError, TypeError):
        raise FetchError(f"{url}: response body is not valid JSON", 200)
    if not isinstance(data, dict):
        raise FetchError(f"{url}: response body is not a JSON object", 200)
    if "items" not in data:
        raise FetchError(f"{url}: response is missing 'items'", 200)
    items = data["items"]
    if not isinstance(items, list):
        raise FetchError(f"{url}: 'items' is not a list", 200)
    next_url = data.get("next")
    if next_url is not None and not isinstance(next_url, str):
        raise FetchError(f"{url}: 'next' is neither a string nor null", 200)
    return items, next_url


def _fetch_page(get, url, sleep, max_retries, base_delay):
    """Fetch one page with retries. Returns (items, next_url_or_None)."""
    attempts = max_retries + 1
    for attempt in range(attempts):
        try:
            status, headers, body = get(url)
        except ConnectionError:
            status, headers = None, {}
            retryable = True
        else:
            retryable = status == 429 or 500 <= status <= 599
            if status == 200:
                # A bad body raises FetchError here and is never retried.
                return _parse_page(url, body)
            if not retryable:
                raise FetchError(f"{url}: unexpected status {status}", status)
        if attempt == attempts - 1:
            if status is None:
                raise FetchError(
                    f"{url}: giving up after {attempts} attempts (connection error)", None
                )
            raise FetchError(
                f"{url}: giving up after {attempts} attempts (status {status})", status
            )
        # Retry number n = attempt + 1 (starting at 1): sleep exactly once.
        n = attempt + 1
        retry_after = _retry_after_seconds(_get_header(headers, "Retry-After"))
        if retry_after is not None:
            sleep(retry_after)
        else:
            sleep(base_delay * 2 ** (n - 1))


def fetch_all(get, url, *, sleep, max_retries=3, base_delay=1.0, max_pages=100):
    """Collect every item of a paginated JSON API into one list, in order."""
    visited = set()
    items = []
    current = url
    pages_fetched = 0
    while current is not None:
        if current in visited:
            raise FetchError(
                f"pagination loop: {current!r} was already requested", None
            )
        if pages_fetched >= max_pages:
            raise FetchError(
                f"page limit of {max_pages} reached; {current!r} not requested", None
            )
        visited.add(current)
        pages_fetched += 1
        page_items, next_url = _fetch_page(get, current, sleep, max_retries, base_delay)
        items.extend(page_items)
        # A missing "next", null or "" ends the pagination.
        current = next_url or None
    return items
