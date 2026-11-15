"""Paginated fetch with retries, using only the Python standard library."""

import json


class FetchError(Exception):
    def __init__(self, message="", status=None):
        super().__init__(message)
        self.status = status


def _header(headers, name):
    """Case-insensitive header lookup."""
    target = name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value
    return None


def _retry_after_int(value):
    """Return the Retry-After value as an int, or None if not ASCII digits."""
    if value and all(c in "0123456789" for c in value):
        return int(value)
    return None


def _retryable(status):
    return status == 429 or 500 <= status <= 599


def _fetch_page(get, url, sleep, max_retries, base_delay):
    """Fetch one page, retrying retryable failures.

    Returns (status, headers, body) of the 200 response, or raises FetchError.
    """
    last_status = None
    last_headers = None
    for attempt in range(max_retries + 1):
        if attempt > 0:
            # Retry number n = attempt: sleep exactly once before it.
            delay = base_delay * 2 ** (attempt - 1)
            if last_status is not None:
                retry_after = _retry_after_int(_header(last_headers, "Retry-After"))
                if retry_after is not None:
                    delay = retry_after
            sleep(delay)
        try:
            status, headers, body = get(url)
        except ConnectionError:
            last_status = None
            last_headers = None
            continue
        last_status = status
        last_headers = headers
        if status == 200:
            return status, headers, body
        if _retryable(status):
            continue
        # Any other status: fail at once, never retried.
        raise FetchError("unexpected status %s for %s" % (status, url), status=status)
    # Retries exhausted (no sleep after the last attempt).
    raise FetchError(
        "giving up on %s after %d attempts" % (url, max_retries + 1),
        status=last_status,
    )


def _parse_page(url, body):
    """Validate a 200 body. Returns (items, next). Raises FetchError(200)."""
    try:
        data = json.loads(body)
    except ValueError:
        raise FetchError("invalid JSON body for %s" % url, status=200) from None
    if not isinstance(data, dict):
        raise FetchError("body is not a JSON object for %s" % url, status=200)
    items = data.get("items")
    if not isinstance(items, list):
        raise FetchError('missing or invalid "items" for %s' % url, status=200)
    nxt = data.get("next")
    if nxt is not None and not isinstance(nxt, str):
        raise FetchError('invalid "next" for %s' % url, status=200)
    return items, nxt


def fetch_all(get, url, *, sleep, max_retries=3, base_delay=1.0, max_pages=100):
    """Collect every item of a paginated JSON API into one list."""
    items = []
    requested = {url}
    current = url
    pages_fetched = 0
    while True:
        status, _headers, body = _fetch_page(
            get, current, sleep, max_retries, base_delay
        )
        page_items, nxt = _parse_page(current, body)
        items.extend(page_items)
        pages_fetched += 1
        if nxt is None or nxt == "":
            return items
        if nxt in requested:
            raise FetchError("pagination loop at %s" % nxt, status=None)
        if pages_fetched >= max_pages:
            raise FetchError(
                "page limit of %d reached" % max_pages, status=None
            )
        requested.add(nxt)
        current = nxt
