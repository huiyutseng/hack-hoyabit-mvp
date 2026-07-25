import unittest

from src.analysis import return_pct, rsi, volatility_pct
from src.day1_mvp import mock_evidence
from src.validation import validate_evidence


class Day3AnalysisTest(unittest.TestCase):
    def test_indicators(self):
        prices = [100, 101, 102, 101, 103, 105, 104, 106, 107, 108, 107, 109, 110, 111, 112]
        self.assertEqual(return_pct(prices), 12.0)
        self.assertGreater(volatility_pct(prices), 0)
        self.assertGreaterEqual(rsi(prices), 0)
        self.assertLessEqual(rsi(prices), 100)

    def test_evidence_validation(self):
        evidence = mock_evidence("ETH")
        self.assertEqual(validate_evidence(evidence, [item.evidence_id for item in evidence]), [])
        self.assertTrue(validate_evidence(evidence, ["UNKNOWN"]))


if __name__ == "__main__":
    unittest.main()

