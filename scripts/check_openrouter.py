"""Diagnose OpenRouter connectivity (no secrets printed)."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

# project root
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import (  # noqa: E402
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    OPENROUTER_MODEL,
    PROXY_URL,
    PROJECT_ROOT,
)


def opener(use_proxy: bool) -> urllib.request.OpenerDirector:
    handlers = []
    if use_proxy and PROXY_URL:
        handlers.append(
            urllib.request.ProxyHandler({"http": PROXY_URL, "https": PROXY_URL})
        )
    return urllib.request.build_opener(*handlers)


def ping(label: str, path: str, *, post_body: dict | None, use_proxy: bool) -> None:
    url = f"{OPENROUTER_BASE_URL.rstrip('/')}/{path.lstrip('/')}"
    headers = {"Authorization": f"Bearer {OPENROUTER_API_KEY.strip()}"}
    data = None
    if post_body is not None:
        data = json.dumps(post_body).encode("utf-8")
        headers["Content-Type"] = "application/json"
        headers["HTTP-Referer"] = "https://github.com/reporting-ai-agent"
        headers["X-Title"] = "Reporting AI Agent"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with opener(use_proxy).open(req, timeout=90) as resp:
            raw = resp.read().decode("utf-8")
            print(f"[{label}] OK HTTP {resp.status}")
            for h in ("x-request-id", "x-openrouter-request-id", "x-ratelimit-remaining"):
                if resp.headers.get(h):
                    print(f"  {h}: {resp.headers.get(h)}")
            if post_body:
                body = json.loads(raw)
                print(f"  response_id: {body.get('id')}")
                if body.get("choices"):
                    txt = body["choices"][0]["message"]["content"]
                    print(f"  content: {str(txt)[:60]}")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        print(f"[{label}] HTTP {exc.code}")
        for h in ("x-request-id", "x-openrouter-request-id"):
            if exc.headers and exc.headers.get(h):
                print(f"  {h}: {exc.headers.get(h)}")
        try:
            err = json.loads(raw)
            print(f"  error: {err.get('error', {}).get('message', raw[:200])}")
            print(f"  user_id: {err.get('user_id')}")
        except json.JSONDecodeError:
            print(f"  body: {raw[:200]}")
    except Exception as exc:
        print(f"[{label}] FAIL {type(exc).__name__}: {exc}")


def main() -> None:
    key = OPENROUTER_API_KEY.strip()
    print("PROJECT_ROOT:", PROJECT_ROOT)
    print("API key loaded:", bool(key), "len:", len(key))
    print("Key prefix ok:", key.startswith("sk-or-") or key.startswith("sk-"))
    print("Model:", OPENROUTER_MODEL)
    print("Proxy enabled:", bool(PROXY_URL))
    print()

    ping("models-direct", "models", post_body=None, use_proxy=False)
    ping("models-proxy", "models", post_body=None, use_proxy=True)
    body = {
        "model": OPENROUTER_MODEL,
        "messages": [{"role": "user", "content": "Say hi in 3 words"}],
        "max_tokens": 30,
    }
    ping("chat-direct", "chat/completions", post_body=body, use_proxy=False)
    ping("chat-proxy", "chat/completions", post_body=body, use_proxy=True)


if __name__ == "__main__":
    main()
