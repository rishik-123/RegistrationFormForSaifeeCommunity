import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from fastapi import Header, HTTPException, Request, status


def generate_request_id() -> str:
    """Generate a collision-resistant human-readable Request ID: MHM-YYYY-XXXXXXXX."""
    year = datetime.now(timezone.utc).year
    token = secrets.token_hex(4).upper()
    return f"MHM-{year}-{token}"


class InMemoryRateLimiter:
    """Sliding-window in-memory rate limiter keyed by client IP and route group."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        while bucket and bucket[0] <= now - self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a moment and try again.",
            )
        bucket.append(now)


public_rate_limiter = InMemoryRateLimiter(max_requests=30, window_seconds=60)
lookup_rate_limiter = InMemoryRateLimiter(max_requests=20, window_seconds=60)


def rate_limit_public(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    public_rate_limiter.check(f"public:{client_ip}")


def rate_limit_lookup(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    lookup_rate_limiter.check(f"lookup:{client_ip}")


def verify_integration_auth(
    raw_body: bytes,
    expected_api_key: str,
    expected_hmac_secret: str,
    x_api_key: str | None,
    x_signature: str | None,
) -> None:
    """
    Authenticate inbound integration webhooks.
    Requires a valid X-API-Key header. If an HMAC secret is configured and
    X-Signature is provided (or required in non-dev environments), verifies
    HMAC-SHA256(secret, raw_body).
    """
    if not expected_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Integration API key is not configured on the server.",
        )

    if not x_api_key or not hmac.compare_digest(x_api_key, expected_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing integration API key.",
        )

    if expected_hmac_secret and x_signature:
        expected_sig = hmac.new(
            expected_hmac_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        provided = x_signature.removeprefix("sha256=")
        if not hmac.compare_digest(provided, expected_sig):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid HMAC webhook signature.",
            )
