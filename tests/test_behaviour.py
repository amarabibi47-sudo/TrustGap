
import unittest

from src.behaviour.behaviour_analyzer import analyze_behaviour


class BehaviourTests(unittest.TestCase):

    def test_detects_reply_to_payment_urgency_and_thread(self):

        email = {
            "sender_email": "finance@lookalike.example",
            "reply_to": "Accounts <reply@outside.example>",
            "receiver_email": "employee@example.com",
            "subject": "URGENT updated payment details",
            "body": "Please review the bank details immediately.",
            "date": "Mon, 02 Nov 2026 02:10:00 +0000",
            "in_reply_to": "<missing@outside.example>",
            "references": ["<missing@outside.example>"],
        }

        result = analyze_behaviour(
            email,
            history=None,
            known_message_ids=set()
        )

        self.assertTrue(result["first_time_sender"])
        self.assertTrue(result["reply_to_mismatch"])
        self.assertTrue(result["payment_language"])
        self.assertTrue(result["urgency_language"])
        self.assertTrue(result["fake_thread_suspected"])

    def test_known_recipient_and_normal_hour(self):

        email = {
            "sender_email": "alex@example.com",
            "receiver_email": "team@example.com",
            "date": "Mon, 02 Nov 2026 09:00:00 +0000",
            "subject": "Routine update",
            "body": "Hello team.",
        }

        history = {
            "message_count": 8,
            "recipients": ["team@example.com"],
            "reply_to_addresses": [],
            "hour_counts": {9: 8},
        }

        result = analyze_behaviour(
            email,
            history,
            known_message_ids=set()
        )

        self.assertFalse(result["first_time_sender"])
        self.assertFalse(result["new_recipient"])
        self.assertFalse(result["unusual_sending_hour"])

    def test_unknown_history_does_not_claim_new_recipient_or_unusual_hour(self):

        email = {
            "sender_email": "new@example.com",
            "receiver_email": "to@example.com",
            "date": "Mon, 02 Nov 2026 03:00:00 +0000"
        }

        result = analyze_behaviour(
            email,
            None,
            known_message_ids=None
        )

        self.assertIsNone(result["new_recipient"])
        self.assertIsNone(result["unusual_sending_hour"])
        self.assertIsNone(result["fake_thread_suspected"])


if __name__ == "__main__":
    unittest.main()
