import json
import re


class FetchError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


_RETRYABLE_MIN, _RETRYABLE_MAX = 500, 599
_DIGITS_RE = re.compile(r"[0-9]+")


def _retryable(status):
    return status == 429 or _RETRYABLE_MIN <= status <= _RETRYABLE_MAX


def _retry_after_seconds(headers):
    """Return an int from a Retry-After header of ASCII digits only, else None."""
    if not headers:
        return None
    for name, value in headers.items():
        if isinstance(name, str) and name.lower() == "retry-after":
            if isinstance(value, str) and _DIGITS_RE.fullmatch(value):
                return int(value)
            return None
    return None


def _parse_page(body):
    """Return (items, next) for a 200 body, or raise FetchError (status 200)."""
    try:
        data = json.loads(body)
    except ValueError:
        raise FetchError("page body is not valid JSON", status=200)
    if not isinstance(data, dict):
        raise FetchError("page body is not a JSON object", status=200)
    if "items" not in data:
        raise FetchError('page body has no "items"', status=200)
    items = data["items"]
    if not isinstance(items, list):
        raise FetchError('"items" is not a list', status=200)
    nxt = data.get("next", None)
    if nxt is not None and not isinstance(nxt, str):
        raise FetchError('"next" is neither a string nor null', status=200)
    return items, nxt


def _fetch_one_page(get, url, sleep, max_retries, base_delay):
    """Fetch a single page, retrying. Returns (status, headers, body) of the
    last attempt; raises FetchError when retries are exhausted or the status
    is not retryable."""
    last_status = None
    for attempt in range(max_retries + 1):
        try:
            status, headers, body = get(url)
        except ConnectionError:
            last_status = None
            if attempt < max_retries:
                sleep(base_delay * 2 ** attempt)
            continue
        last_status = status
        if status == 200:
            return status, headers, body
        if not _retryable(status):
            raise FetchError(f"unexpected status {status}", status=status)
        if attempt < max_retries:
            delay = _retry_after_seconds(headers)
            if delay is None:
                delay = base_delay * 2 ** attempt
            sleep(delay)
    raise FetchError(f"retries exhausted, last status {last_status}", status=last_status)


def fetch_all(get, url, *, sleep, max_retries=3, base_delay=1.0, max_pages=100):
    items_all = []
    if max_pages <= 0:
        return items_all
    requested = set()
    current = url
    pages_fetched = 0
    while current is not None:
        requested.add(current)
        status, headers, body = _fetch_one_page(
            get, current, sleep, max_retries, base_delay
        )
        items, nxt = _parse_page(body)
        items_all.extend(items)
        pages_fetched += 1
        if isinstance(nxt, str) and nxt:
            if pages_fetched >= max_pages:
                raise FetchError(f"page limit {max_pages} exceeded", status=None)
            if nxt in requested:
                raise FetchError(f'loop detected: "{nxt}" already requested', status=None)
            current = nxt
        else:
            current = None
    return items_all
