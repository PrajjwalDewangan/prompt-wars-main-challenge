"""Tests for sliding-window rate limiting, CSP header, and strict email validation."""

from app.rate_limit import SlidingWindowRateLimiter
import pytest
from fastapi import HTTPException


def test_sliding_window_rate_limiter_blocks_burst():
    limiter = SlidingWindowRateLimiter()
    limiter.check("k1", max_requests=2, window_seconds=60)
    limiter.check("k1", max_requests=2, window_seconds=60)
    with pytest.raises(HTTPException) as exc:
        limiter.check("k1", max_requests=2, window_seconds=60)
    assert exc.value.status_code == 429
    assert "Retry-After" in (exc.value.headers or {})


def test_csp_header_present(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    csp = res.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp


def test_invalid_email_format_rejected(client):
    res = client.post(
        "/api/auth/register",
        json={"email": "not-an-email@", "password": "password123", "display_name": "Bad"},
    )
    assert res.status_code == 400
