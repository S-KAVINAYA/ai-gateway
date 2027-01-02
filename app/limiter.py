"""Sliding 60-second window, with a limit per client and one for everybody together.
Kept in memory: it resets on restart and works for one server process only."""
import math
import time
from collections import defaultdict, deque

from app import config

WINDOW = 60
_clients = defaultdict(deque)  # only authenticated names get here, so this cannot grow without limit
_everyone = deque()
_failures = deque()  # (time, address); never longer than the global failure limit


def check(client: str) -> int:
    """Return 0 if allowed, otherwise the number of seconds to wait.
    Must run on the event loop (no await inside), so two requests cannot interleave."""
    now = time.monotonic()
    limits = [(_clients[client], config.RATE_LIMIT_PER_MINUTE),
              (_everyone, config.GLOBAL_RATE_LIMIT_PER_MINUTE)]
    wait = 0
    for times, limit in limits:
        while times and now - times[0] >= WINDOW:
            times.popleft()
        if len(times) >= limit:
            oldest = times[0] if times else now
            wait = max(wait, max(1, math.ceil(WINDOW - (now - oldest))))
    if wait:
        return wait  # a refused request uses up neither limit
    for times, _ in limits:
        times.append(now)
    return 0


def auth_failure(address: str) -> int:
    """Record a wrong API key. Return 0, or the seconds to wait if there were too many."""
    now = time.monotonic()
    while _failures and now - _failures[0][0] >= WINDOW:
        _failures.popleft()
    mine = [when for when, who in _failures if who == address]
    for times, limit in ((mine, config.AUTH_FAIL_LIMIT_PER_IP),
                         ([when for when, _ in _failures], config.AUTH_FAIL_LIMIT_GLOBAL)):
        if len(times) >= limit:
            return max(1, math.ceil(WINDOW - (now - (times[0] if times else now))))
    _failures.append((now, address))
    return 0


def reset():
    _clients.clear()
    _everyone.clear()
    _failures.clear()
