"""Signature check for webhooks.

X-CabalSpy-Event      the event name
X-CabalSpy-Delivery   the event id, the same on every retry (use it to skip duplicates)
X-CabalSpy-Timestamp  Unix seconds
X-CabalSpy-Signature  "sha256=<hex HMAC-SHA256>" over "<timestamp>.<raw body>"
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import TYPE_CHECKING, Any, cast

from ._errors import WebhookVerificationError

if TYPE_CHECKING:
    from ._types import DeployerWebhookEvent, SniperWebhookEvent

__all__ = ["verify_webhook_signature"]


def _header(headers: Any, name: str) -> str | None:
    """Reads a header from any mapping, whatever the case of its keys."""
    for key, value in headers.items():
        if str(key).lower() == name:
            if isinstance(value, (list, tuple)):
                value = value[0] if value else None
            return None if value is None else str(value)
    return None


def verify_webhook_signature(
    payload: bytes | bytearray | str,
    headers: Any,
    secret: str,
    *,
    tolerance: int = 300,
) -> "DeployerWebhookEvent | SniperWebhookEvent":
    """Checks a deployer or sniper webhook and returns the parsed event.

    ``payload`` must be the raw request body, exactly as received: parsing and
    re-encoding the JSON changes the bytes. ``headers`` is the header object of your
    framework or a dict. ``secret`` comes from ``webhooks.create`` or
    ``webhooks.rotate_secret``.

    Raises :class:`~cabalspy.WebhookVerificationError` when a header is missing, the
    timestamp is more than ``tolerance`` seconds away or the signature does not match.

        event = verify_webhook_signature(request.body, request.headers, SECRET)
        if event["event"] == "rug":
            ...
    """
    if not secret:
        raise WebhookVerificationError("Missing webhook secret", code="invalid_secret")
    timestamp = _header(headers, "x-cabalspy-timestamp")
    signature = _header(headers, "x-cabalspy-signature")
    if not timestamp or not signature:
        raise WebhookVerificationError(
            "Missing X-CabalSpy-Timestamp or X-CabalSpy-Signature header", code="missing_headers"
        )
    if not (timestamp.isascii() and timestamp.isdigit()):
        raise WebhookVerificationError("Invalid X-CabalSpy-Timestamp", code="invalid_timestamp")
    if abs(time.time() - int(timestamp)) > tolerance:
        raise WebhookVerificationError(
            "The webhook timestamp is outside the tolerance", code="invalid_timestamp"
        )

    body = payload.encode() if isinstance(payload, str) else bytes(payload)
    mac = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256)
    expected = "sha256=" + mac.hexdigest()
    # Compared as bytes: compare_digest refuses str with non-ASCII characters.
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        raise WebhookVerificationError("The webhook signature does not match", code="invalid_signature")

    try:
        event = json.loads(body)
    except ValueError as exc:
        raise WebhookVerificationError("The webhook body is not valid JSON", code="invalid_payload") from exc
    if not isinstance(event, dict):
        raise WebhookVerificationError("The webhook body is not a JSON object", code="invalid_payload")
    return cast("DeployerWebhookEvent | SniperWebhookEvent", event)
