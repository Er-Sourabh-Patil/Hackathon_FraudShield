"""Explainable, deterministic fraud decisions for feature-enriched UPI events.

The streaming job computes history-dependent features and sends them to this
module.  A trained model may supply ``model_probability``; until that model is
served, the transparent risk score below keeps the demo decision path live and
testable without pretending that rule scores are an ML model.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping


class Decision(str, Enum):
    APPROVE = "APPROVE"
    HOLD = "HOLD"
    BLOCK = "BLOCK"


@dataclass(frozen=True)
class ScoreResult:
    """Decision-service response published to ``scored_txn`` and alerts."""

    txn_id: str
    fraud_probability: float
    decision: Decision
    top_reasons: list[str]
    model_version: str
    rule_hits: list[str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "txn_id": self.txn_id,
            "fraud_probability": self.fraud_probability,
            "decision": self.decision.value,
            "top_reasons": self.top_reasons,
            "model_version": self.model_version,
            "rule_hits": self.rule_hits,
        }


class FraudDecisionEngine:
    """Combine a model score with explicit, auditable payment-risk rules."""

    def __init__(
        self,
        *,
        model_version: str = "rules_v1",
        hold_threshold: float = 0.55,
        block_threshold: float = 0.85,
    ) -> None:
        if not 0 <= hold_threshold < block_threshold <= 1:
            raise ValueError("thresholds must satisfy 0 <= hold < block <= 1")
        self.model_version = model_version
        self.hold_threshold = hold_threshold
        self.block_threshold = block_threshold

    def score(self, event: Mapping[str, Any]) -> ScoreResult:
        """Score a feature-enriched transaction without mutating its payload.

        Required: ``txn_id`` and ``amount``. Optional feature inputs default to
        their safe (non-risky) value so a partially enriched event remains
        processable while upstream validation can record the missing fields.
        """
        txn_id = str(event["txn_id"])
        amount = self._number(event, "amount")
        reasons: list[tuple[float, str, str]] = []

        def add(weight: float, rule: str, reason: str, condition: bool) -> None:
            if condition:
                reasons.append((weight, rule, reason))

        add(0.55, "SIM_CHANGE_HIGH_VALUE", "Recent SIM change with a high-value payment",
            self._flag(event, "sim_change_24h") and amount >= 25_000)
        add(0.35, "NEW_DEVICE", "Transaction from a new device", self._flag(event, "new_device_24h"))
        add(0.30, "NEW_PAYEE_HIGH_VALUE", "New payee with an unusually high amount",
            self._flag(event, "is_new_payee") and amount >= 15_000)
        add(0.25, "OTP_FAILURES", "Recent OTP failures", self._number(event, "otp_fail_count_1h") >= 2)
        add(0.25, "HIGH_VELOCITY", "Unusually high transaction velocity",
            self._number(event, "txn_count_5m") >= 5 or self._number(event, "txn_amount_5m") >= 75_000)
        add(0.20, "LOCATION_ANOMALY", "Large distance from the previous transaction",
            self._number(event, "distance_from_last_txn_km") >= 250)
        add(
            0.15,
            "YOUNG_ACCOUNT",
            "Recently created account",
            event.get("account_age_days") is not None
            and self._number(event, "account_age_days") < 14,
        )

        rule_probability = min(0.99, sum(weight for weight, _, _ in reasons))
        model_probability = event.get("model_probability")
        probability = self._probability(model_probability) if model_probability is not None else rule_probability

        # A simultaneous SIM change and high-value transaction is a hard
        # protection rule, independent of a model's calibration.
        hard_block = any(rule == "SIM_CHANGE_HIGH_VALUE" for _, rule, _ in reasons)
        decision = (
            Decision.BLOCK if hard_block or probability >= self.block_threshold
            else Decision.HOLD if probability >= self.hold_threshold
            else Decision.APPROVE
        )
        ranked = sorted(reasons, key=lambda item: item[0], reverse=True)
        return ScoreResult(
            txn_id=txn_id,
            fraud_probability=round(probability, 4),
            decision=decision,
            top_reasons=[reason for _, _, reason in ranked[:3]],
            model_version=self.model_version,
            rule_hits=[rule for _, rule, _ in ranked],
        )

    @staticmethod
    def _number(event: Mapping[str, Any], key: str) -> float:
        value = event.get(key, 0)
        try:
            return float(value) if value is not None else 0.0
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{key} must be numeric") from exc

    @staticmethod
    def _flag(event: Mapping[str, Any], key: str) -> bool:
        return FraudDecisionEngine._number(event, key) > 0

    @staticmethod
    def _probability(value: Any) -> float:
        probability = float(value)
        if not 0 <= probability <= 1:
            raise ValueError("model_probability must be between 0 and 1")
        return probability
