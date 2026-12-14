"""ML risk scoring wrapper. Uses ml/abuse_model.joblib when trained; otherwise a transparent heuristic
with the same inputs so the pipeline always works."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

MODEL_PATH = Path(__file__).parent.parent / "ml" / "abuse_model.joblib"


def features(order: dict, customer: dict) -> dict:
    orders = max(customer["orders_90d"], 1)
    return {"account_age_days": customer["account_age_days"], "orders_90d": customer["orders_90d"],
            "returns_90d": customer["returns_90d"], "return_rate": customer["returns_90d"] / orders,
            "order_value": order["price"], "is_first_order": int(customer["orders_90d"] <= 1),
            "days_since_delivery": order["delivered_days_ago"], "prior_appeals": customer["prior_appeals"]}


@lru_cache
def _model():
    if MODEL_PATH.exists():
        import joblib
        return joblib.load(MODEL_PATH)
    return None


def abuse_score(f: dict) -> float:
    m = _model()
    if m:
        return float(m["model"].predict_proba([[f[k] for k in m["features"]]])[0, 1])
    s = 0.05 + 0.8 * f["return_rate"] + 0.15 * (f["account_age_days"] < 30) + 0.1 * f["is_first_order"] \
        + 0.05 * min(f["prior_appeals"], 3) + 0.1 * (f["order_value"] > 20000)
    return round(min(s, 0.99), 3)
