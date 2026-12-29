"""Exception hierarchy for the CabalSpy SDK.

Every failure raised by this library is a subclass of :class:`CabalSpyError`, so
callers can branch on the kind of failure instead of parsing message strings.
"""

from __future__ import annotations

from typing import Any


class CabalSpyError(Exception):
    """Base class for every error raised by this library."""

    def __init__(
        self,
        message: str,
        *,
        status: int = 0,
        code: str = "unknown_error",
        request_id: str | None = None,
        docs: str | None = None,
        parameter: str | None = None,
        allowed: list[Any] | None = None,
        rate_limit: "RateLimit | None" = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.request_id = request_id
        self.docs = docs
        self.parameter = parameter
        self.allowed = allowed
        self.rate_limit = rate_limit or RateLimit()

    def __str__(self) -> str:
        parts = [self.message]
        if self.code and self.code != "unknown_error":
            parts.append(f"(code={self.code}")
            if self.parameter:
                parts[-1] += f", parameter={self.parameter}"
            if self.request_id:
                parts[-1] += f", request_id={self.request_id}"
            parts[-1] += ")"
        return " ".join(parts)


class BadRequestError(CabalSpyError):
    """400 — missing_parameter, invalid_parameter or invalid_body."""


class AuthenticationError(CabalSpyError):
    """401 — missing_api_key."""


class PermissionError_(CabalSpyError):
    """403 — invalid_api_key."""


class InsufficientCreditsError(PermissionError_):
    """403 — insufficient_credits. Separate so billing can be handled on its own."""


class NotFoundError(CabalSpyError):
    """404 — wallet_not_found, token_not_found, deployer_not_found or webhook_not_found."""


class ConflictError(CabalSpyError):
    """409 — webhook_limit_reached."""


class RateLimitError(CabalSpyError):
    """429 — rate_limit_exceeded. The limit counts requests per second."""

    def __init__(self, message: str, *, retry_after: float | None = None, **kwargs: Any) -> None:
        super().__init__(message, **kwargs)
        self.retry_after = retry_after


class DemoLimitError(RateLimitError):
    """429 — demo_limit_reached. The public demo key's daily budget is spent.

    Not retried: the budget only resets at the next UTC day. ``upgrade`` holds the
    links to a free test key and to pay per call with x402.
    """

    def __init__(
        self,
        message: str,
        *,
        resets_in_seconds: int | None = None,
        upgrade: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("retry_after", resets_in_seconds)
        super().__init__(message, **kwargs)
        #: Seconds until the demo budget resets, as reported by the server.
        self.resets_in_seconds = resets_in_seconds
        self.upgrade = upgrade or {}


class ServerError(CabalSpyError):
    """5xx — internal_error or service_unavailable."""


class APIConnectionError(CabalSpyError):
    """Network failure, timeout or aborted connection."""


class InvalidResponseError(CabalSpyError):
    """The response was not valid JSON, or did not have the expected envelope."""


class WebhookVerificationError(CabalSpyError):
    """An incoming webhook did not pass :func:`~cabalspy.verify_webhook_signature`."""


class RateLimit:
    """Rate limit state parsed from the X-RateLimit-* response headers."""

    __slots__ = ("limit", "remaining", "reset")

    def __init__(
        self,
        limit: int | None = None,
        remaining: int | None = None,
        reset: int | None = None,
    ) -> None:
        self.limit = limit
        self.remaining = remaining
        #: Unix seconds at which the current window resets. Limits count per second.
        self.reset = reset

    def __repr__(self) -> str:
        return f"RateLimit(limit={self.limit}, remaining={self.remaining}, reset={self.reset})"


def error_from_status(
    status: int,
    body: dict[str, Any] | None,
    rate_limit: RateLimit,
    retry_after: float | None,
    fallback: str,
    *,
    upgrade: dict[str, Any] | None = None,
) -> CabalSpyError:
    """Maps an HTTP status and error body onto the right exception class."""
    body = body or {}
    kwargs: dict[str, Any] = {
        "status": status,
        "code": body.get("code") or f"http_{status}",
        "request_id": body.get("request_id"),
        "docs": body.get("docs"),
        "parameter": body.get("parameter"),
        "allowed": body.get("allowed"),
        "rate_limit": rate_limit,
    }
    message = body.get("message") or fallback

    if status == 400:
        return BadRequestError(message, **kwargs)
    if status == 401:
        return AuthenticationError(message, **kwargs)
    if status == 403:
        if body.get("code") == "insufficient_credits":
            return InsufficientCreditsError(message, **kwargs)
        return PermissionError_(message, **kwargs)
    if status == 404:
        return NotFoundError(message, **kwargs)
    if status == 409:
        return ConflictError(message, **kwargs)
    if status == 429:
        if body.get("code") == "demo_limit_reached":
            resets = body.get("resets_in_seconds")
            return DemoLimitError(
                message,
                retry_after=retry_after if retry_after is not None else resets,
                resets_in_seconds=resets,
                upgrade=upgrade,
                **kwargs,
            )
        return RateLimitError(message, retry_after=retry_after, **kwargs)
    if status >= 500:
        return ServerError(message, **kwargs)
    return CabalSpyError(message, **kwargs)


def is_retryable(exc: BaseException) -> bool:
    """True for failures where retrying with backoff is worthwhile."""
    if isinstance(exc, DemoLimitError):
        return False
    return isinstance(exc, (RateLimitError, ServerError, APIConnectionError))
