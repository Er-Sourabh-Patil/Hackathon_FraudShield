import unittest

from fraud_intelligence.scoring import Decision, FraudDecisionEngine


class FraudDecisionEngineTest(unittest.TestCase):
    def setUp(self):
        self.engine = FraudDecisionEngine()

    def test_low_risk_payment_is_approved(self):
        result = self.engine.score({"txn_id": "txn-1", "amount": 500})
        self.assertEqual(result.decision, Decision.APPROVE)
        self.assertEqual(result.fraud_probability, 0.0)
        self.assertEqual(result.top_reasons, [])

    def test_sim_change_and_high_value_payment_is_blocked(self):
        result = self.engine.score({
            "txn_id": "txn-2", "amount": 30_000, "sim_change_24h": 1,
        })
        self.assertEqual(result.decision, Decision.BLOCK)
        self.assertIn("SIM_CHANGE_HIGH_VALUE", result.rule_hits)
        self.assertIn("Recent SIM change", result.top_reasons[0])

    def test_model_probability_drives_hold_when_no_hard_block(self):
        result = self.engine.score({
            "txn_id": "txn-3", "amount": 2_000, "model_probability": 0.70,
        })
        self.assertEqual(result.decision, Decision.HOLD)
        self.assertEqual(result.fraud_probability, 0.7)

    def test_result_is_json_ready(self):
        result = self.engine.score({"txn_id": "txn-4", "amount": 20_000, "is_new_payee": 1})
        self.assertEqual(result.as_dict()["decision"], "APPROVE")


if __name__ == "__main__":
    unittest.main()
