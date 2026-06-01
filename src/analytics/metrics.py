"""Monthly churn and revenue metrics."""

from __future__ import annotations

import pandas as pd

from src.config import NUM_MONTHS


def compute_monthly_metrics(subscriptions: pd.DataFrame) -> pd.DataFrame:
    subs = subscriptions.copy()
    subs["is_active"] = subs["is_active"].astype(int)

    active_by_month = (
        subs[subs["is_active"] == 1]
        .groupby("month")["user_id"]
        .nunique()
        .rename("active_users")
    )

    paid_by_month = (
        subs[subs["payment_status"] == "paid"]
        .groupby("month")["user_id"]
        .nunique()
        .rename("paid_users")
    )

    revenue_by_month = subs.groupby("month")["amount_paid"].sum().rename("monthly_revenue")

    churned_rows: list[dict] = []
    for month in range(1, NUM_MONTHS + 1):
        if month == 1:
            churned_rows.append({"month": month, "churned_users": 0})
            continue
        prev = subs[subs["month"] == month - 1][["user_id", "is_active"]].rename(
            columns={"is_active": "prev_active"}
        )
        curr = subs[subs["month"] == month][["user_id", "is_active"]].rename(
            columns={"is_active": "curr_active"}
        )
        merged = prev.merge(curr, on="user_id", how="inner")
        churned = int(((merged["prev_active"] == 1) & (merged["curr_active"] == 0)).sum())
        churned_rows.append({"month": month, "churned_users": churned})

    churned_df = pd.DataFrame(churned_rows).set_index("month")["churned_users"]

    metrics = pd.DataFrame(index=range(1, NUM_MONTHS + 1))
    metrics.index.name = "month"
    metrics["active_users"] = active_by_month
    metrics["paid_users"] = paid_by_month
    metrics["churned_users"] = churned_df
    metrics["monthly_revenue"] = revenue_by_month
    metrics = metrics.fillna(0)

    prev_active = metrics["active_users"].shift(1).fillna(0)
    metrics["churn_rate"] = metrics.apply(
        lambda r: (
            r["churned_users"] / prev_active.loc[r.name]
            if prev_active.loc[r.name] > 0
            else 0.0
        ),
        axis=1,
    )

    metrics["arpu"] = metrics.apply(
        lambda r: (
            r["monthly_revenue"] / r["active_users"] if r["active_users"] > 0 else 0.0
        ),
        axis=1,
    )

    metrics = metrics.reset_index()
    for col in ["monthly_revenue", "churn_rate", "arpu"]:
        metrics[col] = metrics[col].round(4)
    metrics["active_users"] = metrics["active_users"].astype(int)
    metrics["paid_users"] = metrics["paid_users"].astype(int)
    metrics["churned_users"] = metrics["churned_users"].astype(int)

    return metrics


def save_metrics(df: pd.DataFrame, path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
