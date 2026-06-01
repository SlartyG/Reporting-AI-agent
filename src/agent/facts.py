"""Build structured facts for LLM narrative from metrics and validation."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from src.analytics.validation import ValidationResult


def _trend_direction(series: pd.Series) -> str:
    if len(series) < 2:
        return "flat"
    non_zero = series[series != 0]
    if len(non_zero) >= 2:
        first, last = float(non_zero.iloc[0]), float(non_zero.iloc[-1])
    else:
        first, last = float(series.iloc[0]), float(series.iloc[-1])
    if first == 0 and last == 0:
        return "flat"
    delta_pct = (last - first) / first if first else (1.0 if last > 0 else 0.0)
    if abs(delta_pct) < 0.05:
        return "flat"
    return "up" if last > first else "down"


def build_facts(metrics: pd.DataFrame, validation: ValidationResult) -> dict[str, Any]:
    m = metrics.sort_values("month")
    rev = m["monthly_revenue"]
    churn = m["churn_rate"]
    arpu = m["arpu"]

    churn_positive = m[m["churn_rate"] > 0]
    peak_churn_idx = churn_positive["churn_rate"].idxmax() if not churn_positive.empty else m["churn_rate"].idxmax()
    low_churn_idx = (
        churn_positive["churn_rate"].idxmin() if not churn_positive.empty else m["churn_rate"].idxmin()
    )

    facts: dict[str, Any] = {
        "period_months": int(m["month"].max()),
        "cohort_start_users": int(m.loc[m["month"] == 1, "active_users"].iloc[0]),
        "cohort_end_active_users": int(m.loc[m["month"] == m["month"].max(), "active_users"].iloc[0]),
        "revenue_month_1": float(rev.iloc[0]),
        "revenue_month_12": float(rev.iloc[-1]),
        "revenue_change_pct": round(
            (float(rev.iloc[-1]) - float(rev.iloc[0])) / float(rev.iloc[0]) * 100, 2
        )
        if float(rev.iloc[0]) > 0
        else 0.0,
        "revenue_trend": _trend_direction(rev),
        "churn_trend": _trend_direction(churn),
        "arpu_trend": _trend_direction(arpu),
        "peak_churn_month": int(m.loc[peak_churn_idx, "month"]),
        "peak_churn_rate": float(m.loc[peak_churn_idx, "churn_rate"]),
        "lowest_churn_month": int(m.loc[low_churn_idx, "month"]),
        "lowest_churn_rate": float(m.loc[low_churn_idx, "churn_rate"]),
        "total_revenue": round(float(rev.sum()), 2),
        "avg_arpu": round(float(arpu.mean()), 4),
        "validation_passed": validation.passed,
        "validation_issues": [
            {"check": i.check, "severity": i.severity, "message": i.message}
            for i in validation.issues
        ],
        "monthly_metrics": m.to_dict(orient="records"),
    }
    return facts


def facts_to_json(facts: dict[str, Any]) -> str:
    return json.dumps(facts, ensure_ascii=False, indent=2)
