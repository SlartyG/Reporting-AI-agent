"""Synthetic subscription data for 1000 users over 12 months."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import NUM_MONTHS, NUM_USERS, PLANS


def _sample_churn_month(rng: np.random.Generator) -> int:
    """Last active month (1..12). Geometric-style retention decay."""
    probs = np.array([0.08, 0.10, 0.11, 0.12, 0.12, 0.11, 0.10, 0.09, 0.08, 0.07, 0.06, 0.06])
    probs = probs / probs.sum()
    return int(rng.choice(np.arange(1, NUM_MONTHS + 1), p=probs))


def generate_subscriptions(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    plan_names = list(PLANS.keys())

    rows: list[dict] = []
    for user_idx in range(1, NUM_USERS + 1):
        user_id = f"U{user_idx:04d}"
        plan = rng.choice(plan_names, p=[0.65, 0.35])
        monthly_price = PLANS[plan]
        last_active_month = _sample_churn_month(rng)
        failed_payment_prob = 0.03

        for month in range(1, NUM_MONTHS + 1):
            is_active = month <= last_active_month
            if not is_active:
                payment_status = "none"
                amount_paid = 0.0
            else:
                if rng.random() < failed_payment_prob:
                    payment_status = "failed"
                    amount_paid = 0.0
                else:
                    payment_status = "paid"
                    amount_paid = monthly_price

            rows.append(
                {
                    "user_id": user_id,
                    "month": month,
                    "plan": plan,
                    "monthly_price": round(monthly_price, 2),
                    "payment_status": payment_status,
                    "amount_paid": round(amount_paid, 2),
                    "is_active": int(is_active),
                }
            )

    df = pd.DataFrame(rows)
    return df.sort_values(["user_id", "month"]).reset_index(drop=True)


def save_subscriptions(df: pd.DataFrame, path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
