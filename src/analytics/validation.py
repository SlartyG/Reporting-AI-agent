"""Data quality checks for subscriptions and metrics."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from src.analytics.metrics import compute_monthly_metrics
from src.config import NUM_MONTHS, NUM_USERS, REVENUE_SPIKE_THRESHOLD


@dataclass
class ValidationIssue:
    check: str
    severity: str  # critical | warning | info
    message: str


@dataclass
class ValidationResult:
    passed: bool
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def critical_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "critical")


def run_validation(
    subscriptions: pd.DataFrame, metrics: pd.DataFrame
) -> ValidationResult:
    issues: list[ValidationIssue] = []
    subs = subscriptions.copy()

    if subs.duplicated(subset=["user_id", "month"]).any():
        issues.append(
            ValidationIssue(
                "unique_user_month",
                "critical",
                "Duplicate (user_id, month) rows found.",
            )
        )

    if not set(subs["month"].unique()).issubset(set(range(1, NUM_MONTHS + 1))):
        issues.append(
            ValidationIssue(
                "month_range",
                "critical",
                "Month values must be between 1 and 12.",
            )
        )

    m1_users = subs[subs["month"] == 1]["user_id"].nunique()
    if m1_users != NUM_USERS:
        issues.append(
            ValidationIssue(
                "cohort_size",
                "critical",
                f"Month 1 must have {NUM_USERS} users, found {m1_users}.",
            )
        )

    if (subs["monthly_price"] < 0).any() or (subs["amount_paid"] < 0).any():
        issues.append(
            ValidationIssue(
                "non_negative_amounts",
                "critical",
                "Negative prices or amounts detected.",
            )
        )

    churned = subs[subs["is_active"] == 0]
    if ((churned["payment_status"] == "paid") | (churned["amount_paid"] > 0)).any():
        issues.append(
            ValidationIssue(
                "churned_no_payments",
                "critical",
                "Churned users must not have paid status or positive amount_paid.",
            )
        )

    for month, group in subs.groupby("month"):
        expected_rev = group["amount_paid"].sum()
        metric_row = metrics[metrics["month"] == month]
        if metric_row.empty:
            continue
        actual_rev = float(metric_row["monthly_revenue"].iloc[0])
        if abs(expected_rev - actual_rev) > 0.01:
            issues.append(
                ValidationIssue(
                    "revenue_consistency",
                    "critical",
                    f"Month {month}: revenue mismatch (raw {expected_rev:.2f} vs metrics {actual_rev:.2f}).",
                )
            )

    for month, group in subs.groupby("month"):
        active = int((group["is_active"] == 1).sum())
        paid = int((group["payment_status"] == "paid").sum())
        if paid > active:
            issues.append(
                ValidationIssue(
                    "paid_lte_active",
                    "warning",
                    f"Month {month}: paid_users ({paid}) exceeds active_users ({active}).",
                )
            )

    recomputed = compute_monthly_metrics(subs)
    merge = metrics.merge(
        recomputed,
        on="month",
        suffixes=("_saved", "_recomputed"),
    )
    numeric_cols = [
        "active_users",
        "paid_users",
        "churned_users",
        "monthly_revenue",
        "churn_rate",
        "arpu",
    ]
    for col in numeric_cols:
        diff = (merge[f"{col}_saved"] - merge[f"{col}_recomputed"]).abs().max()
        if diff > 0.01:
            issues.append(
                ValidationIssue(
                    "metrics_recompute",
                    "critical",
                    f"Saved metrics differ from recomputed for column {col} (max diff {diff}).",
                )
            )

    rev = metrics.sort_values("month")["monthly_revenue"].values
    for i in range(1, len(rev)):
        if rev[i - 1] > 0:
            change = abs(rev[i] - rev[i - 1]) / rev[i - 1]
            if change > REVENUE_SPIKE_THRESHOLD:
                churn_m = int(metrics[metrics["month"] == i + 1]["churned_users"].iloc[0])
                issues.append(
                    ValidationIssue(
                        "revenue_spike",
                        "info",
                        f"Month {i + 1}: revenue changed {change:.0%} MoM (churned_users={churn_m}).",
                    )
                )

    for user_id, group in subs.groupby("user_id"):
        active_series = group.sort_values("month")["is_active"].values
        if not _is_monotonic_churn(active_series):
            issues.append(
                ValidationIssue(
                    "churn_monotonicity",
                    "critical",
                    f"User {user_id}: is_active must not return to 1 after churn.",
                )
            )
            break

    passed = not any(i.severity == "critical" for i in issues)
    return ValidationResult(passed=passed, issues=issues)


def _is_monotonic_churn(active_series) -> bool:
    churned = False
    for v in active_series:
        if v == 0:
            churned = True
        elif churned and v == 1:
            return False
    return True
