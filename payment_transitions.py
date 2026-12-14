"""Small, dependency-free helpers for one-shot payment-request state changes."""

from __future__ import annotations

import hashlib
import hmac


_ALLOWED_DECISIONS = {"approved", "rejected"}


def transition_pending_request(conn, request_id: int, decision: str, processed_at: str) -> bool:
    """Atomically move a pending request to a final decision.

    The caller owns the transaction. Returning ``False`` means another handler
    (or the cashier) already processed the request, so no entitlement should be
    granted again.
    """
    if decision not in _ALLOWED_DECISIONS:
        raise ValueError(f"Unsupported payment decision: {decision!r}")

    cursor = conn.execute(
        "UPDATE payment_requests "
        "SET status = ?, processed_at = ? "
        "WHERE id = ? AND status = 'pending'",
        (decision, processed_at, request_id),
    )
    return cursor.rowcount == 1


def verify_service_result_signature(
    secret: str,
    uid: int,
    service_key: str,
    result: str,
    grant_id: str,
    signature: str,
    request_id: str = "",
) -> bool:
    """Verify the Cashier's HMAC format for service-payment notifications."""
    parts = ["service_result", str(uid), service_key, result, grant_id]
    if request_id:
        parts.append(request_id)
    payload = ":".join(parts).encode()
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
