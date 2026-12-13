
import unittest

from src.modeling.risk_levels import (
    assign_risk_level,
    get_risk_details
)


class RiskLevelTests(unittest.TestCase):

    def test_low_risk(self):
        self.assertEqual(
            assign_risk_level(0.10), "Low"
        )

    def test_medium_risk(self):
        self.assertEqual(
            assign_risk_level(0.50), "Medium"
        )

    def test_high_risk(self):
        self.assertEqual(
            assign_risk_level(0.90), "High"
        )

    def test_boundaries(self):
        self.assertEqual(
            assign_risk_level(0.30), "Medium"
        )

        self.assertEqual(
            assign_risk_level(0.70), "High"
        )

    def test_invalid_probability(self):
        with self.assertRaises(ValueError):
            assign_risk_level(1.5)

    def test_risk_details(self):
        result = get_risk_details(0.85)

        self.assertEqual(
            result["risk_level"], "High"
        )

        self.assertIn(
            "description", result
        )


if __name__ == "__main__":
    unittest.main()
