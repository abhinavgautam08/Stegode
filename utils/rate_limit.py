"""
Simple rate limiting helper for Stegode (no extra packages needed).

This helps stop bots or attackers from guessing passwords, OTP codes,
or spamming the login and QR code pages.

How it works (in plain English):
- DSA used: Hash Map (cache dictionary) with a fixed time window — O(1) lookup.
- We store a tiny counter inside Django's in-memory cache (LocMemCache).
- Every failed try or request bumps the counter by 1.
- If the counter reaches the limit, we ask the user to wait a few minutes.
- On a successful login, we reset the counter back to 0.
"""

from django.core.cache import cache


def get_client_ip(request):
    """Safely read the visitor's IP address."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def is_rate_limited(bucket, identifier, limit=8, window_seconds=300):
    """
    Record one attempt and return True if the user hit the limit.

    Example:
        if is_rate_limited("login", get_client_ip(request), limit=8, window_seconds=300):
            messages.error(request, "Too many attempts. Please wait 5 minutes.")
    """
    key = f"rl:{bucket}:{identifier}"
    attempts = cache.get(key, 0)
    if attempts >= limit:
        return True
    cache.set(key, attempts + 1, timeout=window_seconds)
    return False


def clear_rate_limit(bucket, identifier):
    """Reset the counter back to zero (for example, after a valid login)."""
    cache.delete(f"rl:{bucket}:{identifier}")
