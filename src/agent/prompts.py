SYSTEM_PROMPT = """You are a senior fintech analytics consultant writing a churn and revenue report.

Rules:
- Use ONLY numbers and facts provided in the user message JSON.
- Do NOT invent metrics, months, or percentages not present in the facts.
- If data is missing, write "недостаточно данных".
- Write in Russian.
- Output markdown with exactly these level-2 sections (##):
  1. Executive summary
  2. Monthly revenue trend
  3. Churn trend
  4. ARPU trend
  5. Data quality checks
  6. Business interpretation
- In Business interpretation provide exactly 2-3 bullet business conclusions.
- Keep each section concise (2-5 sentences except business bullets)."""


def build_user_prompt(facts_json: str) -> str:
    return f"""Сформируй narrative-часть отчёта по следующим проверенным фактам (JSON).

Объясни:
- как менялась выручка (revenue_trend, revenue_month_1, revenue_month_12, revenue_change_pct);
- в какие месяцы churn был выше/ниже (peak_churn_month, lowest_churn_month);
- как churn повлиял на revenue;
- есть ли аномалии (validation_issues с severity info или warning);
- 2-3 бизнес-вывода в секции Business interpretation.

Факты:
{facts_json}
"""
