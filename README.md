# Reporting AI Agent — Churn & Revenue

AI/reporting-агент для тестового задания: синтетические данные подписочного fintech, расчёт метрик, data quality checks и отчёт с бизнес-интерпретацией.

## Быстрый старт (Windows)

```powershell
cd "c:\Users\veselov.a50\Reporting AI agent"
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Впишите OPENROUTER_API_KEY в .env
python -m src.main --seed 42
```

Без LLM (только шаблонный narrative):

```powershell
python -m src.main --seed 42 --no-llm
```

Артефакты:

- `data/subscriptions.csv` — сырые данные (1000 users × 12 months)
- `data/monthly_metrics.csv` — агрегированные метрики
- `output/report.md` — итоговый отчёт

## Интерпретация данных и метрик

**Гранулярность:** одна строка = состояние подписки пользователя в календарном месяце `1..12`.

| Поле | Описание |
|------|----------|
| `user_id` | Идентификатор пользователя |
| `month` | Месяц (1–12) |
| `plan` | `basic` (9.99) или `premium` (19.99) |
| `monthly_price` | Цена плана |
| `payment_status` | `paid`, `failed`, `none` (после churn) |
| `amount_paid` | Сумма оплаты (`monthly_price` при `paid`, иначе 0) |
| `is_active` | 1 — подписка активна, 0 — churn |

**Синтетическая модель:**

- В месяц 1 — когорта из 1000 пользователей.
- У каждого пользователя случайный «последний активный месяц» (retention decay).
- После churn: `is_active=0`, `payment_status=none`, `amount_paid=0`.
- У активных ~3% месяцев с `failed` (без оплаты, но ещё active).

**Метрики по месяцу m:**

| Метрика | Формула |
|---------|---------|
| `active_users` | count distinct `user_id` where `is_active=1` |
| `paid_users` | count where `payment_status=paid` |
| `churned_users` | active в m-1 и не active в m (для m=1 → 0) |
| `monthly_revenue` | sum(`amount_paid`) |
| `churn_rate` | `churned_users / active_users_{m-1}` (m=1 → 0) |
| `arpu` | `monthly_revenue / active_users` (если 0 active → 0) |

## Agentic approach

### Роль агента

`ReportingAgent` ([`src/agent/orchestrator.py`](src/agent/orchestrator.py)) **не выполняет математику через LLM**. Он:

1. Планирует и логирует шаги pipeline.
2. Вызывает детерминированный код (генерация, метрики, валидация).
3. Собирает **facts JSON** для narrative.
4. Запрашивает у LLM только интерпретацию по проверенным фактам.
5. Склеивает финальный `report.md`.

### Шаги workflow

```
plan → generate_data → compute_metrics → validate → build_facts → generate_narrative → assemble_report
```

### Где код, где LLM

| Задача | Реализация |
|--------|------------|
| Генерация CSV | `src/data/generator.py` |
| Метрики | `src/analytics/metrics.py` |
| Data quality | `src/analytics/validation.py` |
| Facts / тренды | `src/agent/facts.py` |
| Narrative (6 секций) | OpenRouter → `src/llm/openrouter_client.py` |
| Таблицы в отчёте | `src/report/render.py` (pandas) |

### Prompts

- **System:** fintech-аналитик; только факты из JSON; не выдумывать числа; 6 секций markdown.
- **User:** JSON facts + вопросы из ТЗ (выручка, churn, влияние на revenue, аномалии, 2–3 вывода).

Файл: [`src/agent/prompts.py`](src/agent/prompts.py).

### Guardrails

- LLM не получает сырой CSV (только агрегаты ≤ 12 строк + validation issues).
- При **critical** validation — LLM пропускается, отчёт на шаблоне.
- Retry до 2 раз при коротком/пустом ответе LLM.
- Fallback: шаблонный narrative из facts (`--no-llm` или нет API key).
- Temperature 0.2 (config).

### Почему такой подход

- **Воспроизводимость:** `--seed` даёт идентичный CSV.
- **Корректность:** churn/revenue считаются кодом, не моделью.
- **Качество отчёта:** LLM фокусируется на интерпретации, а не на арифметике.

## OpenRouter

Модель по умолчанию: `qwen/qwen3-next-80b-a3b-instruct:free`.

Переменные в `.env`:

```
OPENROUTER_API_KEY=...
OPENROUTER_MODEL=qwen/qwen3-next-80b-a3b-instruct:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
PROXY_URL=http://127.0.0.1:7890
```

`PROXY_URL` опционален — используется только для HTTP-запросов к OpenRouter.

Повтор только narrative (без перегенерации CSV):

```powershell
python -m src.main --llm-only
```

Free-модель может иметь rate limits — клиент делает retry с backoff; при ошибке используется template fallback.

HTTP-запросы к OpenRouter выполняются через стандартную библиотеку Python (`urllib`), отдельный `openai` SDK не требуется.

### Диагностика OpenRouter

```powershell
python -m src.main --check-openrouter
# или
python scripts/check_openrouter.py
```

**Если в панели OpenRouter «пусто», но скрипт отвечает HTTP 429 с `user_id`:** запросы доходят до вашего аккаунта, но бесплатная модель `*:free` часто режется на стороне провайдера (Venice) до успешного completion — такие попытки могут не отображаться в Activity как обычные списания.

**Что сделать:** смените модель на платную без суффикса `:free`. Проверенные варианты (работают с вашим ключом):

| Модель | Цена (~) | Для чего |
|--------|----------|----------|
| `google/gemini-2.0-flash-001` | очень дёшево | **рекомендуем** — быстрый, хорош для отчётов |
| `openai/gpt-4o-mini` | дёшево | стабильный, хорошее качество текста |
| `qwen/qwen-2.5-7b-instruct` | самый дешёвый | экономия, базовый narrative |
| `meta-llama/llama-3.2-3b-instruct` | дешёвый | минимальная стоимость |
| `deepseek/deepseek-chat` | средне | альтернатива |

Подбор моделей:

```powershell
python scripts/list_models.py
python scripts/list_models.py --test
```

Пример `.env`:

```env
OPENROUTER_MODEL=google/gemini-2.0-flash-001
```

## Структура проекта

```
src/
  main.py              # CLI
  config.py
  agent/               # orchestrator, facts, prompts
  data/generator.py
  analytics/           # metrics, validation
  llm/openrouter_client.py
  report/render.py
data/                  # generated CSV
output/report.md
```

## Ограничения

- Синтетические данные упрощены (нет апгрейдов плана, win-back).
- Churn определяется через `is_active` (не отдельное поле `churned_at`).
- Для сдачи тестового задания достаточно одного прогона с зафиксированным `seed`.
