# FraudShield ML Scoring Contract

**Owner:** Suyash — Fraud intelligence

This is the integration boundary between stream feature engineering and the
real-time fraud-decision service. The stream layer computes features using
state and event history; the decision service never derives hidden state from
raw events.

## Input: `feature_enriched_txn`

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `txn_id` | string | yes | Immutable transaction identifier. |
| `amount` | number | yes | UPI amount in INR. |
| `txn_count_5m`, `txn_amount_5m` | number | no | Payer's five-minute rolling activity. |
| `is_new_payee` | 0/1 | no | First payer-to-payee transfer in the configured lookback. |
| `distance_from_last_txn_km` | number | no | Geo-distance from the payer's preceding transaction. |
| `sim_change_24h`, `new_device_24h` | 0/1 | no | Recent app/device-risk indicators. |
| `otp_fail_count_1h` | integer | no | Failed OTP attempts in the prior hour. |
| `account_age_days` | number | no | Days since customer onboarding. |
| `model_probability` | 0–1 | no | Probability from the trained model once model serving is enabled. |

Missing optional fields are treated as zero by the rule engine. The stream job
should still record missing-feature metrics; a missing signal is not evidence
that the signal was safe.

## Output: `scored_txn`

```json
{
  "txn_id": "TXN_10001",
  "fraud_probability": 0.94,
  "decision": "HOLD",
  "top_reasons": ["Recent SIM change with a high-value payment"],
  "model_version": "rules_v1",
  "rule_hits": ["SIM_CHANGE_HIGH_VALUE"]
}
```

## Decision policy

| Condition | Decision |
|---|---|
| Recent SIM change and amount at least ₹25,000 | `BLOCK` |
| Score at least 0.85 | `BLOCK` |
| Score from 0.55 to below 0.85 | `HOLD` |
| Otherwise | `APPROVE` |

The bundled `rules_v1` score is a transparent fallback for integration and
demo readiness. It is **not** presented as an ML model. A trained model should
set `model_probability`, carry a versioned model name, and be evaluated on a
chronological holdout before it replaces the fallback.

## Local verification

```bash
python -m unittest discover -s tests -t . -v
```
