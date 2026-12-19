# Hackathon-FraudShield

Real-Time Big Data Hackathon Team 10 · 🛡️ FraudShield — real-time UPI fraud detection.

## Current components

- `simulator/`: generates UPI transaction events and publishes to Kafka.
- `kafka/`: idempotent Confluent Kafka producer configuration.
- `fraud_intelligence/`: explainable approval, hold and block decisions for
  feature-enriched events.

## Fraud decision service

The decision engine is intentionally independent from Kafka and Spark so it can
be unit-tested, embedded in a stream consumer, or exposed through an API.
Its input/output schema and policy are documented in
[`docs/ML_SCORING_CONTRACT.md`](docs/ML_SCORING_CONTRACT.md).

Run its tests from the repository root:

```bash
python -m unittest discover -s tests -t . -v
```
