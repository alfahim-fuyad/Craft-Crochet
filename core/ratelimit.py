"""Cache-based rate limiting — fixed-window counters, no Redis needed.

Uses the dedicated `ratelimit` cache alias (large MAX_ENTRIES, short TTL) so
counters never evict the site-content cache and never grow unbounded.

    allowed, retry_after = hit("login-ip:" + ip, limit=15, window=300)
    if not allowed: show "try again in Ns"

Counters are two tiny cache operations per protected view — negligible RAM.
"""
from django.core.cache import cache
from django.utils import timezone


def client_ip(request):
    """Visitor IP. Behind the reverse proxy (Render/hostless) the edge sends
    X-Forwarded-For; fall back to REMOTE_ADDR when it is absent."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    for part in forwarded.split(","):
        ip = part.strip()
        if ip:
            return ip
    return request.META.get("REMOTE_ADDR", "unknown")


def hit(key, limit, window):
    """Register one hit for `key`; allow at most `limit` per `window` seconds.

    Returns (allowed, retry_after_seconds) — retry_after is 0 when allowed.
    """
    bucket = int(timezone.now().timestamp() // window)
    cache_key = f"rl:{key}:{bucket}"
    # add() only creates the key when missing → race-free initialization
    created = cache.add(cache_key, 0, timeout=window)
    if created:
        try:
            cache.incr(cache_key)
        except ValueError:
            pass  # expired between add and incr — next hit starts fresh
        return True, 0
    try:
        count = cache.incr(cache_key)
    except ValueError:
        return True, 0  # expired between our checks — fail open, window is tiny
    if count <= limit:
        return True, 0
    retry_after = max(1, (bucket + 1) * window - int(timezone.now().timestamp()))
    return False, retry_after
