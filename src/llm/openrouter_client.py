"""OpenRouter LLM client (HTTP, no extra SDK required)."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request

from src.agent.prompts import SYSTEM_PROMPT, build_user_prompt
from src.config import (
    LLM_TEMPERATURE,
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    OPENROUTER_MODEL,
    PROXY_URL,
)

logger = logging.getLogger(__name__)

MIN_NARRATIVE_LENGTH = 200
MAX_RETRIES = 5


def _parse_retry_after(exc: urllib.error.HTTPError) -> float | None:
    if exc.headers:
        header = exc.headers.get("Retry-After")
        if header and str(header).replace(".", "", 1).isdigit():
            return float(header)
    try:
        body = json.loads(exc.read().decode("utf-8"))
        meta = body.get("error", {}).get("metadata", {})
        if "retry_after_seconds" in meta:
            return float(meta["retry_after_seconds"]) + 1.0
    except (json.JSONDecodeError, ValueError, TypeError):
        pass
    return None


def _retry_delay(exc: BaseException, attempt: int) -> float:
    if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
        parsed = _parse_retry_after(exc)
        if parsed is not None:
            return min(90.0, parsed)
        return min(90.0, 5.0 * (2**attempt))
    return min(30.0, 2.0 * (2**attempt))


def _build_opener() -> urllib.request.OpenerDirector:
    if PROXY_URL:
        logger.info("Using proxy for OpenRouter requests")
        handler = urllib.request.ProxyHandler({"http": PROXY_URL, "https": PROXY_URL})
        return urllib.request.build_opener(handler)
    return urllib.request.build_opener()


def _call_openrouter(system: str, user: str) -> str:
    url = f"{OPENROUTER_BASE_URL.rstrip('/')}/chat/completions"
    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": LLM_TEMPERATURE,
    }
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY.strip()}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/reporting-ai-agent",
            "X-Title": "Reporting AI Agent",
        },
        method="POST",
    )
    opener = _build_opener()
    with opener.open(request, timeout=120) as response:
        request_id = response.headers.get("x-request-id") or response.headers.get(
            "x-openrouter-request-id"
        )
        if request_id:
            logger.info("OpenRouter request id: %s", request_id)
        body = json.loads(response.read().decode("utf-8"))
    response_id = body.get("id")
    if response_id:
        logger.info("OpenRouter response id: %s", response_id)
    return (body["choices"][0]["message"]["content"] or "").strip()


def generate_narrative(facts_json: str, *, use_llm: bool = True) -> tuple[str, str]:
    """
    Returns (narrative_markdown, source) where source is 'llm' or 'template'.
    """
    if not use_llm or not OPENROUTER_API_KEY:
        logger.warning("LLM skipped: no API key or use_llm=False")
        return _template_narrative(facts_json), "template"

    user_prompt = build_user_prompt(facts_json)

    for attempt in range(MAX_RETRIES):
        try:
            content = _call_openrouter(SYSTEM_PROMPT, user_prompt)
            if len(content) >= MIN_NARRATIVE_LENGTH:
                return content, "llm"
            logger.warning("LLM response too short, retry %s", attempt + 1)
        except urllib.error.HTTPError as exc:
            req_id = (
                exc.headers.get("x-request-id")
                if exc.headers
                else None
            ) or (
                exc.headers.get("x-openrouter-request-id") if exc.headers else None
            )
            logger.warning(
                "LLM call failed (attempt %s): HTTP %s%s",
                attempt + 1,
                exc.code,
                f" request_id={req_id}" if req_id else "",
            )
            if attempt < MAX_RETRIES - 1:
                delay = _retry_delay(exc, attempt)
                logger.info("Retrying in %.0f seconds...", delay)
                time.sleep(delay)
        except (
            urllib.error.URLError,
            TimeoutError,
            KeyError,
            json.JSONDecodeError,
        ) as exc:
            logger.warning("LLM call failed (attempt %s): %s", attempt + 1, exc)
            if attempt < MAX_RETRIES - 1:
                delay = _retry_delay(exc, attempt)
                logger.info("Retrying in %.0f seconds...", delay)
                time.sleep(delay)

    return _template_narrative(facts_json), "template"


def _template_narrative(facts_json: str) -> str:
    facts = json.loads(facts_json)
    issues = facts.get("validation_issues", [])
    issue_lines = "\n".join(f"- [{i['severity']}] {i['message']}" for i in issues[:8])
    if not issue_lines:
        issue_lines = "- Критических проблем не зафиксировано."

    return f"""## Executive summary

За {facts['period_months']} месяцев когорта сократилась с {facts['cohort_start_users']} до {facts['cohort_end_active_users']} активных пользователей. Выручка изменилась с {facts['revenue_month_1']:.2f} до {facts['revenue_month_12']:.2f} ({facts['revenue_change_pct']:+.1f}% к старту). Общая выручка за период: {facts['total_revenue']:.2f}.

## Monthly revenue trend

Тренд выручки: **{facts['revenue_trend']}**. Снижение выручки связано с оттоком активной базы и уменьшением числа успешных оплат.

## Churn trend

Тренд churn rate: **{facts['churn_trend']}**. Пик оттока в месяце {facts['peak_churn_month']} (churn rate {facts['peak_churn_rate']:.2%}), минимум в месяце {facts['lowest_churn_month']} ({facts['lowest_churn_rate']:.2%}).

## ARPU trend

Тренд ARPU: **{facts['arpu_trend']}**. Средний ARPU за период: {facts['avg_arpu']:.2f}.

## Data quality checks

Проверки пройдены: **{'да' if facts['validation_passed'] else 'нет'}**.

{issue_lines}

## Business interpretation

- Сокращение активной базы напрямую давит на monthly revenue; удержание в ранних месяцах критично для LTV.
- Месяцы с повышенным churn ({facts['peak_churn_month']}) требуют отдельного анализа причин оттока и таргетированных retention-кампаний.
- Фокус на снижении failed payments и улучшении conversion в paid у оставшихся active users может стабилизировать ARPU при падающей базе.
"""
