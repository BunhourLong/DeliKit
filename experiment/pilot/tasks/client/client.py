class FetchError(Exception):
    pass


def fetch_all(get, url, *, sleep, max_retries=3, base_delay=1.0, max_pages=100):
    raise NotImplementedError
