"""Paginated fetch with retries. Standard library only."""

import json


class FetchError(Exception):
    """Raised when a page cannot be fetched or is malformed.

    ``status`` is the status of the last response received for the page that
    failed (200 for a bad body), or None when that page's last attempt raised
    ConnectionError, or for loop / page-limit errors.
    """

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def _retry_after(headers):
    """Return the Retry-After value as an int if it consists only of ASCII
    digits, else None. Header names are case-insensitive."""
    value = next((v for k, v in headers.items() if k.lower() == "retry-after"), None)
    if value is not None and value.isascii() and value.isdigit():
        return int(value)
    return None


def _is_retryable(status):
    return status == 429 or 500 <= status <= 599


def _fetch_page(get, sleep, url, max_retries, base_delay):
    """Fetch one page, retrying retryable failures. Returns
    (status, headers, body) of the successful 200 response."""
    for attempt in range(max_retries + 1):
        try:
            status, headers, body = get(url)
        except ConnectionError:
            status, headers = None, None
        else:
            if status == 200:
                return status, headers, body
            if not _is_retryable(status):
                # Any other status fails at once, without sleeping.
                raise FetchError("unexpected status %s for %r" % (status, url), status=status)
        # Retryable failure. Sleep before the next attempt, never after the
        # last one.
        if attempt == max_retries:
            raise FetchError(
                "gave up on %r after %d attempt(s), last status %s" % (url, attempt + 1, status),
                status=status,
            )
        delay = _retry_after(headers) if headers is not None else None
        if delay is None:
            delay = base_delay * 2 ** attempt
        sleep(delay)
    raise AssertionError("unreachable")


def _parse_page(status, body):
    """Validate a 200 body. Returns the parsed object or raises FetchError(200)."""
    try:
        data = json.loads(body)
    except ValueError:
        raise FetchError("200 body is not valid JSON", status=status) from None
    if not isinstance(data, dict):
        raise FetchError("200 body is not a JSON object", status=status)
    if "items" not in data:
        raise FetchError("200 body has no \"items\"", status=status)
    if not isinstance(data["items"], list):
        raise FetchError("\"items\" is not a list", status=status)
    nxt = data.get("next")
    if nxt is not None and not isinstance(nxt, str):
        raise FetchError("\"next\" is neither a string nor null", status=status)
    return data


def fetch_all(get, url, *, sleep, max_retries=3, base_delay=1.0, max_pages=100):
    """Collect every item of a paginated JSON API starting at ``url``.

    ``get(url)`` returns ``(status, headers, body)`` and may raise
    ConnectionError. ``sleep(seconds)`` is called between retry attempts.
    Returns one list of items in the order received.
    """
    items = []
    requested = set()  # URLs fetched so far; the start URL counts.
    current = url
    pages = 0
    while True:
        if current in requested:
            raise FetchError("loop: %r was already requested" % current, status=None)
        status, headers, body = _fetch_page(get, sleep, current, max_retries, base_delay)
        requested.add(current)
        pages += 1
        data = _parse_page(status, body)
        items.extend(data["items"])
        nxt = data.get("next")
        if nxt is None or nxt == "":
            return items
        if pages >= max_pages:
            raise FetchError(
                "page limit reached: last of %d page(s) names a next page" % pages,
                status=None,
            )
        current = nxt
