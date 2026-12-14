import sqlite3
import unittest

from payment_transitions import transition_pending_request, verify_service_result_signature


class PaymentTransitionTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE TABLE payment_requests "
            "(id INTEGER PRIMARY KEY, status TEXT, processed_at TEXT)"
        )
        self.conn.execute(
            "INSERT INTO payment_requests(id, status) VALUES(1, 'pending')"
        )
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_pending_request_can_be_approved_once(self):
        self.assertTrue(
            transition_pending_request(self.conn, 1, "approved", "2026-12-14T12:00:00")
        )
        self.assertFalse(
            transition_pending_request(self.conn, 1, "approved", "2026-12-14T12:00:01")
        )
        self.assertFalse(
            transition_pending_request(self.conn, 1, "rejected", "2026-12-14T12:00:02")
        )
        row = self.conn.execute(
            "SELECT status, processed_at FROM payment_requests WHERE id=1"
        ).fetchone()
        self.assertEqual(row, ("approved", "2026-12-14T12:00:00"))

    def test_missing_or_already_processed_request_is_unchanged(self):
        self.assertFalse(
            transition_pending_request(self.conn, 99, "rejected", "2026-12-14T12:00:00")
        )
        self.conn.execute(
            "UPDATE payment_requests SET status='rejected' WHERE id=1"
        )
        self.conn.commit()
        self.assertFalse(
            transition_pending_request(self.conn, 1, "approved", "2026-12-14T12:00:01")
        )

    def test_only_final_decisions_are_allowed(self):
        with self.assertRaises(ValueError):
            transition_pending_request(self.conn, 1, "pending", "2026-12-14T12:00:00")

    def test_service_signature_supports_optional_request_id(self):
        import hashlib
        import hmac

        secret = "test-sync-secret"
        payload = "service_result:42:video:APPROVED:grant123:req456"
        signature = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()

        self.assertTrue(verify_service_result_signature(
            secret, 42, "video", "APPROVED", "grant123", signature, "req456"
        ))
        self.assertFalse(verify_service_result_signature(
            secret, 42, "video", "APPROVED", "grant123", signature, "other"
        ))


if __name__ == "__main__":
    unittest.main()
