# Paginated fetch with retries

Implement `fetch_all` and `FetchError` in `client.py` using Python's standard
library only.

```python
fetch_all(get, url, *, sleep, max_retries=3, base_delay=1.0, max_pages=100)
```

It collects every item of a paginated JSON API, starting at `url`, and returns
them as one list in the order received.

`get(url)` is supplied by the caller. It returns `(status, headers, body)`: an
`int`, a `dict` of header name to `str`, and a `str`. It may raise
`ConnectionError`. `sleep(seconds)` is supplied by the caller; never call
`time.sleep`.

## Pages

- A page is a status 200 response whose body is a JSON object with `"items"` (a
  list) and optionally `"next"` (the URL of the next page, a string). A missing
  `"next"`, `null` or `""` ends the pagination.
- A 200 body that is not valid JSON, is not an object, has no `"items"`, has
  `"items"` that is not a list, or has a `"next"` that is neither a string nor
  `null` raises `FetchError`. This is never retried.
- If a `"next"` URL was already requested during this call, raise `FetchError`
  (a loop) without requesting it again.
- At most `max_pages` pages are fetched. If the last allowed page still names a
  next page, raise `FetchError` without requesting it.

## Retries

- A retryable failure is status 429, any status from 500 to 599, or `get`
  raising `ConnectionError`.
- Each page may be retried up to `max_retries` times, so it gets at most
  `max_retries + 1` attempts. The count starts again for every page.
- Before retry number `n` of a page (starting at 1), call `sleep(delay)` exactly
  once, with `delay = base_delay * 2 ** (n - 1)`.
- If the failed response has a `Retry-After` header whose value consists only of
  ASCII digits `0`-`9`, call `sleep` with that number as an `int` instead.
  Header names are case-insensitive. Any other value is ignored and the normal
  delay is used.
- When the retries are used up, raise `FetchError`. Do not sleep after the last
  attempt.
- Any other status (not 200 and not retryable) raises `FetchError` at once.

## FetchError

A subclass of `Exception` with a `status` attribute: the status of the last
response received for the page that failed (200 for a bad body), or `None` when
that page's last attempt raised `ConnectionError`. For a loop or the page limit,
`status` is `None`.

Include tests that demonstrate the behaviour. Run
`python3 -m unittest -v test_public` and any tests you add. Do not inspect files
outside this directory.
