# Before / after examples

Every example shows the code, so each claim in the docstring can be
traced to a line. Google style.

## `rewrite`: stale facts, filler and repeated types

Before:

```python
def get_active_users(db: Session, limit: int = 100) -> list[User]:
    """
    This function is used to get the active users from the database.

    Args:
        db (Session): The database session.
        limit (int): The limit.
        offset (int): The offset.

    Returns:
        list[User]: A list of users.

    Raises:
        NotFoundError: If there are no users.
    """
    return (
        db.query(User)
        .filter(User.is_active, User.deleted_at.is_(None))
        .order_by(User.created_at.desc())
        .limit(limit)
        .all()
    )
```

After:

```python
def get_active_users(db: Session, limit: int = 100) -> list[User]:
    """Return up to ``limit`` active, not soft-deleted users, newest first.

    An empty list means no active users; there is no offset/pagination.
    """
```

Report: "`get_active_users`: docstring documented a non-existent
`offset` parameter and a `NotFoundError` that is never raised." The one
parameter worth explaining fits in the summary, so there is no `Args:`
section to keep complete.

## `rewrite`: a good docstring stays byte for byte

```python
def parse_duration(value: str) -> int:
    """Parse a ``"1h30m"``-style duration into seconds.

    Raises:
        ValueError: The string is empty or has an unknown unit.
    """
    parts = _PART.findall(value)
    if not parts or "".join(n + u for n, u in parts) != value:
        raise ValueError(f"invalid duration: {value!r}")
    return sum(int(n) * _FACTORS[u] for n, u in parts)
```

No change: accurate, concise, lint-clean.

## `add`: do not fill gaps with plausible behavior

```python
class Notifier:
    def __init__(self, client: "PushClient") -> None:
        self._client = client

    def notify(self, user: User, text: str) -> str:
        if not user.push_token:
            raise MissingTokenError(user.id)
        return self._client.send(user.push_token, text[:240])
```

Bad (retries, `ConnectionError` and "delivered" are not in this code):

```python
        """Send a push notification, retrying up to 3 times.

        Returns:
            The delivery receipt once the message is delivered.

        Raises:
            ConnectionError: The push service is unreachable.
        """
```

Good:

```python
        """Send a push notification; text is cut to 240 characters.

        Returns:
            Whatever ``PushClient.send`` returns for the message.

        Raises:
            MissingTokenError: The user has no push token.
        """
```

Report: "Unverified: retry and error behavior of `PushClient.send` (not
in the target)."

## `add`: side effects and errors

```python
def publish(event: Event, *, retries: int = 3) -> str:
    """Publish an event to the broker and return its message id.

    Retries only on ``ConnectionError``, sleeping 1 s between attempts.

    Args:
        event: Serialized with ``model_dump_json()``.
        retries: Extra attempts after the first one; 0 disables retries.

    Raises:
        BrokerUnavailable: All attempts failed to connect.
    """
    payload = event.model_dump_json()
    for attempt in range(retries + 1):
        try:
            return _broker.send(event.topic, payload)
        except ConnectionError as exc:
            if attempt == retries:
                raise BrokerUnavailable(event.topic) from exc
            time.sleep(1)
```

## `add`: class, constructor and property

```python
class Quota:
    """Monthly API quota of one tenant."""

    def __init__(self, limit: int, used: int = 0) -> None:
        """Create a quota.

        Args:
            limit: Requests allowed per calendar month.
            used: Requests already made this month.
        """
        self.limit = limit
        self.used = used

    @property
    def remaining(self) -> int:
        """Requests left this month; never negative."""
        return max(self.limit - self.used, 0)
```

## `add`: generator

```python
def iter_pages(client: Client, url: str) -> Iterator[list[dict]]:
    """Fetch a paginated collection lazily, one request per page.

    Follows ``next`` links until a page has none.

    Yields:
        The ``items`` list of each page.
    """
    while url:
        page = client.get(url).json()
        yield page["items"]
        url = page.get("next")
```

## `add`: parameters without annotations

```python
def chunked(seq, n):
    """Split ``seq`` into slices of ``n`` items; the last may be shorter.

    ``seq`` must support ``len()`` and slicing; chunks keep its type.

    Raises:
        ValueError: ``n`` is zero or negative.
    """
    if n <= 0:
        raise ValueError("n must be positive")
    return [seq[i:i + n] for i in range(0, len(seq), n)]
```

The type is described by what the code needs, not guessed. Report:
"Suggest annotations for `chunked`."

## `add`: async function

```python
async def fetch_all(urls: list[str], client: Client, limit: int = 5) -> list[bytes]:
    """Download all URLs, at most ``limit`` at a time.

    Results are in the order of ``urls``. The first failed request
    raises its error; requests still running are not cancelled.
    """
    semaphore = asyncio.Semaphore(limit)

    async def one(url: str) -> bytes:
        async with semaphore:
            return (await client.get(url)).content

    return await asyncio.gather(*(one(u) for u in urls))
```

Not "Asynchronously download": `async def` already says so. The
ordering and the failure behavior come from `asyncio.gather` without
`return_exceptions`.

## `add`: module

```python
"""Retry and backoff helpers for outbound HTTP calls.

All delays are in seconds. Functions without the ``_async`` suffix
call ``time.sleep`` and must not be used inside the event loop.
"""
```
