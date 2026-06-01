"""Assemble final markdown report."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from src.analytics.validation import ValidationResult


def _to_markdown_table(df: pd.DataFrame) -> str:
    headers = list(df.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(row[h]) for h in headers) + " |")
    return "\n".join(lines)


def metrics_table_markdown(metrics: pd.DataFrame) -> str:
    display = metrics.copy()
    display["churn_rate"] = display["churn_rate"].map(lambda x: f"{x:.2%}")
    display["monthly_revenue"] = display["monthly_revenue"].map(lambda x: f"{x:,.2f}")
    display["arpu"] = display["arpu"].map(lambda x: f"{x:.2f}")
    return _to_markdown_table(display)


def assemble_report(
    narrative: str,
    metrics: pd.DataFrame,
    validation: ValidationResult,
    narrative_source: str,
) -> str:
    table = metrics_table_markdown(metrics)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    header = f"""# Churn & Revenue Report

_Сгенерировано: {generated_at} | Narrative source: {narrative_source}_

---

## Метрики по месяцам (расчёт кодом)

{table}

---

"""

    footer = f"""

---

## Сводка проверок данных (код)

- **Статус:** {'PASSED' if validation.passed else 'FAILED'}
- **Всего замечаний:** {len(validation.issues)} (critical: {validation.critical_count})

"""
    for issue in validation.issues:
        footer += f"- **[{issue.severity}]** {issue.check}: {issue.message}\n"

    return header + narrative.strip() + footer


def save_report(content: str, path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
