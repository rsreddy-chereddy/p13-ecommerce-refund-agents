"""Policy governance with an ASYMMETRIC design:
- The system may say YES on its own only when the downside is small (low value, low risk, evidence ok).
- It may ask for more information on its own.
- It may NEVER say NO on its own: any rejection is a recommendation that a human reviewer must confirm.
A wrong automatic approval costs one refund; a wrong automatic rejection costs a customer, so the
cheap mistake is automated and the expensive one is not."""
from __future__ import annotations

AUTO_APPROVE_MAX_VALUE = 5000
RETURN_WINDOW_DAYS = 10
NON_RETURNABLE = {"innerwear", "perishables"}


def decide(order: dict, intake: dict, risk: float, image: dict | None, appeal: bool = False) -> dict:
    reasons = []
    if order["category"] in NON_RETURNABLE:
        return {"action": "human_review", "recommendation": "reject", "reasons": ["non-returnable category"]}
    if order["delivered_days_ago"] > RETURN_WINDOW_DAYS:
        return {"action": "human_review", "recommendation": "reject", "reasons": ["outside return window"]}

    needs_photo = intake.get("claims_damage") or intake.get("reason_category") in {"defective", "wrong_item",
                                                                                     "not_as_described"}
    if needs_photo and image is None:
        return {"action": "request_info", "needed": "a clear photo of the item showing the issue",
                "reasons": ["photo required for this return reason"]}
    if image is not None and not image.get("matches_product", True):
        return {"action": "human_review", "recommendation": "reject",
                "reasons": [f"photo does not match ordered product ({image.get('observation')})"]}

    if risk >= 0.7:
        reasons.append(f"high abuse risk {risk:.2f}")
        if not appeal:
            return {"action": "request_info", "needed": "the original packaging photo and the product tag",
                    "reasons": reasons}
        return {"action": "human_review", "recommendation": "reject", "reasons": reasons + ["appeal received"]}
    if order["price"] > AUTO_APPROVE_MAX_VALUE:
        return {"action": "human_review", "recommendation": "approve",
                "reasons": [f"value {order['price']} above auto-approve limit {AUTO_APPROVE_MAX_VALUE}"]}
    if risk >= 0.35:
        return {"action": "human_review", "recommendation": "approve", "reasons": [f"medium risk {risk:.2f}"]}
    return {"action": "auto_approve", "reasons": ["low value, low risk, evidence consistent"]}
