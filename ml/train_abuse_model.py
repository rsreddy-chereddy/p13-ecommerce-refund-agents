"""Traditional ML component: return-abuse risk classifier (scikit-learn), trained on synthetic history.
Replace generate() with the client's labelled returns. python ml/train_abuse_model.py -> ml/abuse_model.joblib"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.model_selection import train_test_split

FEATURES = ["account_age_days", "orders_90d", "returns_90d", "return_rate", "order_value",
            "is_first_order", "days_since_delivery", "prior_appeals"]


def generate(n: int = 6000, seed: int = 7):
    rng = np.random.default_rng(seed)
    age = rng.integers(1, 2000, n)
    orders = rng.poisson(4, n) + 1
    returns = np.minimum(rng.binomial(orders, rng.beta(1.5, 8, n)), orders)
    rate = returns / orders
    value = rng.lognormal(7.5, 0.9, n)
    first = (orders == 1).astype(int)
    since = rng.integers(0, 30, n)
    appeals = rng.poisson(0.2, n)
    logit = (-3 + 4.5 * rate + 0.9 * (age < 30) + 0.0004 * value + 0.6 * first + 0.5 * appeals
             + 0.04 * since + 0.3 * (returns > 3))
    y = rng.random(n) < 1 / (1 + np.exp(-logit))
    X = np.column_stack([age, orders, returns, rate, value, first, since, appeals])
    return X, y.astype(int)


def main():
    X, y = generate()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=0, stratify=y)
    model = GradientBoostingClassifier(random_state=0).fit(Xtr, ytr)
    p = model.predict_proba(Xte)[:, 1]
    print(classification_report(yte, p > 0.5))
    print("ROC AUC:", round(roc_auc_score(yte, p), 3))
    joblib.dump({"model": model, "features": FEATURES}, Path(__file__).with_name("abuse_model.joblib"))


if __name__ == "__main__":
    main()
