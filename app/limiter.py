"""Sliding window limit: each user gets N requests in any 60 seconds.
Kept in memory, so it resets on restart and works for one server only."""
import math
import time
from collections import defaultdict, deque

from app import config

WINDOW = 60
_history = defaultdict(deque)


def check(user_id: str) -> int:
    """Return 0 if allowed, otherwise the number of seconds to wait."""
    now = time.monotonic()
    times = _history[user_id]
    while times and now - times[0] >= WINDOW:
        times.popleft()
    if len(times) >= config.RATE_LIMIT_PER_MINUTE:
        return max(1, math.ceil(WINDOW - (now - times[0])))
    times.append(now)
    return 0


def reset():
    _history.clear()
