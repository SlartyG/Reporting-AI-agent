"""List affordable OpenRouter models and optionally test chat."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL, PROXY_URL  # noqa: E402

SUGGESTED = [
    "google/gemini-2.0-flash-001",
    "google/gemini-2.5-flash-preview",
    "openai/gpt-4o-mini",
    "meta-llama/llama-3.2-3b-instruct",
    "qwen/qwen-2.5-7b-instruct",
    "deepseek/deepseek-chat",
    "mistralai/mistral-small-3.1-24b-instruct",
    "anthropic/claude-3-haiku",
]


def opener() -> urllib.request.OpenerDirector:
    handlers = []
    if PROXY_URL:
        handlers.append(
            urllib.request.ProxyHandler({"http": PROXY_URL, "https": PROXY_URL})
        )
    return urllib.request.build_opener(*handlers)


def fetch_models() -> list[dict]:
    url = f"{OPENROUTER_BASE_URL.rstrip('/')}/models"
    req = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {OPENROUTER_API_KEY.strip()}"}
    )
    with opener().open(req, timeout=60) as resp:
        data = json.loads(resp.read().decode())
    return data.get("data", data)


def price(m: dict) -> float:
    p = m.get("pricing") or {}
    try:
        return float(p.get("prompt", 999) or 999) + float(p.get("completion", 999) or 999)
    except (TypeError, ValueError):
        return 999.0


def test_chat(model_id: str) -> str:
    url = f"{OPENROUTER_BASE_URL.rstrip('/')}/chat/completions"
    payload = json.dumps(
        {
            "model": model_id,
            "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
            "max_tokens": 10,
        }
    ).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY.strip()}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/reporting-ai-agent",
            "X-Title": "Reporting AI Agent",
        },
    )
    try:
        with opener().open(req, timeout=90) as resp:
            body = json.loads(resp.read().decode())
            return f"OK — {body.get('choices', [{}])[0].get('message', {}).get('content', '')[:40]}"
    except urllib.error.HTTPError as exc:
        err = exc.read().decode()[:200]
        return f"HTTP {exc.code} — {err}"


def main() -> None:
    models = fetch_models()
    by_id = {m["id"]: m for m in models}

    print("=== Рекомендуемые модели (проверка наличия + цена) ===\n")
    for mid in SUGGESTED:
        m = by_id.get(mid)
        if not m:
            print(f"  [нет в каталоге] {mid}")
            continue
        pr = m.get("pricing") or {}
        print(
            f"  {mid}\n"
            f"    prompt=${float(pr.get('prompt', 0)):.8f} "
            f"completion=${float(pr.get('completion', 0)):.8f}"
        )

    print("\n=== Топ-12 самых дешёвых (не :free) ===\n")
    paid = [m for m in models if ":free" not in m.get("id", "")]
    paid.sort(key=price)
    for m in paid[:12]:
        pr = m.get("pricing") or {}
        print(
            f"  {m['id'][:60]:60} "
            f"${float(pr.get('prompt', 0)):.2e}/${float(pr.get('completion', 0)):.2e}"
        )

    if "--test" in sys.argv:
        print("\n=== Быстрый тест chat (первые 4 из списка рекомендуемых) ===\n")
        for mid in SUGGESTED[:4]:
            if mid in by_id:
                print(f"  {mid}: {test_chat(mid)}")


if __name__ == "__main__":
    main()
