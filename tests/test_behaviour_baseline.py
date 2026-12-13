
import unittest

from src.behaviour.behaviour_analyzer import analyze_behaviour


class BehaviourBaselineTests(unittest.TestCase):

    def setUp(self):

        self.email = {
            "sender_email": "finance@northwind.example",
            "receiver_email": "new-recipient@trustgap.example",
            "reply_to": "finance@northwind.example",
            "date": "Mon, 02 Nov 2026 03:00:00 +0000",
            "subject": "Routine update",
            "body": "Hello, sharing an update.",
            "in_reply_to": "<known-thread@example.com>",
            "references": ["<known-thread@example.com>"]
        }

        self.history = {
            "message_count": 12,
            "recipients": [
                "old-recipient@trustgap.example"
            ],
            "reply_to_addresses": [
                "finance@northwind.example"
            ],
            "hour_counts": {
                9: 12
            }
        }

    def test_unusual_hour_and_new_recipient(self):

        result = analyze_behaviour(
            self.email,
            self.history,
            known_message_ids={
                "<known-thread@example.com>"
            }
        )

        self.assertFalse(result["first_time_sender"])
        self.assertTrue(result["unusual_sending_hour"])
        self.assertTrue(result["new_recipient"])
        self.assertFalse(result["fake_thread_suspected"])

    def test_unknown_thread_reference(self):

        result = analyze_behaviour(
            self.email,
            self.history,
            known_message_ids=set()
        )

        self.assertTrue(result["fake_thread_suspected"])


if __name__ == "__main__":
    unittest.main()
