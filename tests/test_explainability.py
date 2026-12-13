
import unittest

from src.explainability.explanation_templates import (
    describe_feature,
    build_human_explanation
)


class ExplainabilityTests(unittest.TestCase):

    def test_feature_name(self):

        result = describe_feature("lookalike_flag")

        self.assertEqual(
            result,
            "Lookalike domain detected"
        )

    def test_positive_shap_contribution(self):

        data = {
            "model_name": "random_forest",
            "prediction_label": "attack",
            "prediction_probability": 0.91,
            "threshold": 0.5,
            "output_scale": "probability",
            "feature_contributions": [
                {
                    "feature": "lookalike_flag",
                    "value": 0.35
                },
                {
                    "feature": "payment_language",
                    "value": 0.20
                }
            ]
        }

        result = build_human_explanation(data)

        self.assertEqual(
            result["prediction"],
            "attack"
        )

        self.assertEqual(
            len(result["risk_factors"]),
            2
        )

        self.assertEqual(
            result["risk_factors"][0]["feature"],
            "lookalike_flag"
        )

    def test_negative_shap_contribution(self):

        data = {
            "prediction_probability": 0.10,
            "prediction_label": "legitimate",
            "feature_contributions": [
                {
                    "feature": "auth_all_pass",
                    "value": -0.30
                }
            ]
        }

        result = build_human_explanation(data)

        self.assertEqual(
            len(result["reassuring_factors"]),
            1
        )

        self.assertEqual(
            result["reassuring_factors"][0]["feature"],
            "auth_all_pass"
        )

    def test_empty_contributions(self):

        data = {
            "prediction_probability": 0.5,
            "prediction_label": "legitimate",
            "feature_contributions": []
        }

        result = build_human_explanation(data)

        self.assertEqual(
            len(result["risk_factors"]),
            0
        )

        self.assertEqual(
            len(result["reassuring_factors"]),
            0
        )

    def test_unknown_feature(self):

        result = describe_feature(
            "some_future_feature"
        )

        self.assertEqual(
            result,
            "Some future feature"
        )


if __name__ == "__main__":
    unittest.main()
