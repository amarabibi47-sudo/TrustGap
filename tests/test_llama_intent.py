
import unittest

from src.ai.llama_intent import analyze_intent


class LlamaIntentTests(unittest.TestCase):

    def test_rules_fallback_detects_payment_and_urgency(self):

        result = analyze_intent(
            "Urgent updated payment details",
            "Please review the updated bank details urgently.",
            enabled=False
        )

        self.assertEqual(
            result["provider"],
            "rules_fallback"
        )

        self.assertTrue(
            result["intent"]["payment_redirection"]
        )

        self.assertTrue(
            result["intent"]["urgency"]
        )

    def test_rules_fallback_detects_credentials(self):

        result = analyze_intent(
            "Account verification",
            "Please verify your account password.",
            enabled=False
        )

        self.assertTrue(
            result["intent"]["credential_request"]
        )

    def test_normal_email_has_no_matching_intents(self):

        result = analyze_intent(
            "Weekly project update",
            "Hello team, here is our regular project update.",
            enabled=False
        )

        self.assertFalse(
            result["intent"]["payment_redirection"]
        )

        self.assertFalse(
            result["intent"]["credential_request"]
        )

        self.assertFalse(
            result["intent"]["urgency"]
        )


if __name__ == "__main__":
    unittest.main()
