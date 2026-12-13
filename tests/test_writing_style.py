
import json
import sqlite3
import unittest

from src.writing_style.writing_style_analyzer import (
    new_profile,
    update_profile,
    analyze_writing_style
)

from src.writing_style.style_store import (
    ensure_style_schema,
    update_style_profile
)


class WritingStyleTests(unittest.TestCase):

    def test_insufficient_history(self):

        profile = {
            "total_words": 100,
            "message_count": 2,
            "feature_stats": {}
        }

        result = analyze_writing_style(
            "Hello team, please review the project update.",
            profile
        )

        self.assertEqual(
            result["status"],
            "insufficient_history"
        )

        self.assertIsNone(result["anomaly"])

    def test_profile_build_and_analysis(self):

        sample = (
            "Hello team, I reviewed the project update "
            "and will send a detailed summary tomorrow morning. "
            "Please let me know if you need any changes "
            "before the meeting. "
        ) * 10

        profile = new_profile()

        profile = update_profile(
            profile,
            sample
        )

        profile = update_profile(
            profile,
            sample
        )

        self.assertGreaterEqual(
            profile["total_words"],
            500
        )

        result = analyze_writing_style(
            sample,
            profile
        )

        self.assertEqual(
            result["status"],
            "analyzed"
        )

        self.assertFalse(
            result["anomaly"]
        )

    def test_sqlite_does_not_store_email_body(self):

        conn = sqlite3.connect(":memory:")

        try:

            ensure_style_schema(conn)

            secret_body = (
                "PRIVATE TEST BODY "
                "this should never appear in the profile"
            )

            email = {
                "sender_email": "alex@example.com",
                "message_id": "<private-test@example.com>",
                "body": secret_body
            }

            first = update_style_profile(
                conn,
                email
            )

            second = update_style_profile(
                conn,
                email
            )

            self.assertTrue(first)
            self.assertFalse(second)

            row = conn.execute(
                """
                SELECT profile_json
                FROM writing_style_profiles
                WHERE sender_email = ?
                """,
                ("alex@example.com",)
            ).fetchone()

            self.assertIsNotNone(row)

            self.assertNotIn(
                secret_body,
                row[0]
            )

            profile = json.loads(row[0])

            self.assertGreater(
                profile["total_words"],
                0
            )

        finally:

            conn.close()


if __name__ == "__main__":
    unittest.main()
