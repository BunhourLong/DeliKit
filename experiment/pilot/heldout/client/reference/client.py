import json
import re


class FetchError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def _retry_after(headers):
    for name, value in headers.items():
        if name.lower() == "retry-after" and isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
            return int(value)
    return None


def _fetch_page(get, url, sleep, max_retries, base_delay):
    for attempt in range(max_retries + 1):
        status, headers = None, {}
        try:
            status, headers, body = get(url)
        except ConnectionError:
            pass
        else:
            if status == 200:
                return body
            if status != 429 and not 500 <= status <= 599:
                raise FetchError("unexpected status %s" % status, status)
        if attempt == max_retries:
            raise FetchError("retries used up for %s" % url, status)
        delay = _retry_after(headers)
        sleep(base_delay * 2 ** attempt if delay is None else delay)


def fetch_all(get, url, *, sleep, max_retries=3, base_delay=1.0, max_pages=100):
    items, seen, pages = [], set(), 0
    while True:
        seen.add(url)
        body = _fetch_page(get, url, sleep, max_retries, base_delay)
        pages += 1
        try:
            data = json.loads(body)
        except ValueError:
            raise FetchError("body is not JSON", 200) from None
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise FetchError("bad page", 200)
        next_url = data.get("next")
        if next_url is not None and not isinstance(next_url, str):
            raise FetchError("bad next", 200)
        items.extend(data["items"])
        if not next_url:
            return items
        if next_url in seen:
            raise FetchError("loop at %s" % next_url)
        if pages >= max_pages:
            raise FetchError("page limit reached")
        url = next_url
