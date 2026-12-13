
import unittest

from src.store.db import Store


class StoreF6Tests(unittest.TestCase):

    def test_store_exposes_thread_ids_and_cc_recipients(self):

        store = Store(":memory:")

        try:

            added = store.add_message({
                "sender_email": "alex@example.com",
                "message_id": "<known@example.com>",
                "date": "Mon, 02 Nov 2026 09:00:00 +0000",
                "receiver_email": "to@example.com",
                "cc_recipients": [
                    {
                        "name": "CC",
                        "email": "cc@example.com"
                    }
                ],
            })

            self.assertTrue(added)

            self.assertIn(
                "<known@example.com>",
                store.known_message_ids()
            )

            history = store.get_contact(
                "alex@example.com"
            )

            self.assertIn(
                "to@example.com",
                history["recipients"]
            )

            self.assertIn(
                "cc@example.com",
                history["recipients"]
            )

        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
