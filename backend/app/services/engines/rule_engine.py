"""Deterministic rule engine.

Separates hard business rules from AI reasoning.
Rules override AI when conditions are met.
"""

from backend.app.core.config import get_settings

settings = get_settings()


class RuleEngine:
    """Evaluates deterministic rules that override or gate AI outputs."""

    def requires_approval(self, confidence: float, override: bool = False) -> bool:
        """Determine if human approval is required.

        Rules:
        1. AI confidence below threshold → always requires approval
        2. User overriding AI recommendation → always requires approval
        3. Configurable per-org rules (future: loaded from DB)
        """
        if override:
            return True
        if confidence < settings.AI_APPROVAL_REQUIRED_BELOW:
            return True
        return False

    def validate_confidence(self, confidence: float) -> dict:
        """Check if AI confidence meets minimum threshold.

        Returns action to take if below threshold.
        """
        if confidence < settings.AI_CONFIDENCE_THRESHOLD:
            return {
                "valid": False,
                "action": "request_more_info",
                "message": f"AI confidence ({confidence:.2f}) below threshold ({settings.AI_CONFIDENCE_THRESHOLD}). "
                           f"More information is needed.",
            }
        return {"valid": True, "action": "proceed", "message": "Confidence acceptable"}

    def check_budget_approval(self, estimated_cost: dict, org_settings: dict) -> bool:
        """Check if budget exceeds auto-approval threshold."""
        max_auto = org_settings.get("max_auto_approve_budget", 10000)
        max_amount = estimated_cost.get("max_amount", 0)
        return float(max_amount) > float(max_auto)

    def evaluate_rules(self, rules: list[dict], context: dict) -> list[dict]:
        """Evaluate a list of org-defined rules against context.

        Each rule has:
          - condition: {field: str, operator: str, value: any}
          - action: {type: str, ...}
        """
        triggered = []
        for rule in rules:
            condition = rule.get("condition", {})
            field = condition.get("field")
            operator = condition.get("operator")
            value = condition.get("value")

            ctx_value = context.get(field)
            if ctx_value is None:
                continue

            match = False
            if operator == "eq":
                match = ctx_value == value
            elif operator == "gt":
                match = float(ctx_value) > float(value)
            elif operator == "lt":
                match = float(ctx_value) < float(value)
            elif operator == "in":
                match = ctx_value in value
            elif operator == "contains":
                match = value in str(ctx_value)

            if match:
                triggered.append(rule.get("action", {}))

        return triggered
