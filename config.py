"""Configuration — a mini-dotenv + typed env helpers + a pluggable model hook,
in the spirit of the Exoskeleton's config.py but stdlib-only.

No secrets live in code. .env (gitignored) or the real environment supplies
YANDEX_API_KEY / YANDEX_FOLDER_ID / MODEL_ENDPOINT etc. Model calls go through
one indirection (`call_model`) so the whole harness runs offline with a
deterministic stub and swaps to a real endpoint by setting MODEL_ENDPOINT.
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Callable, Optional

_ROOT = os.path.dirname(os.path.abspath(__file__))


def _load_dotenv(path: str) -> None:
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


# Load stroevik/.env first, then fall back to the repo-parent .env (the operator
# keeps YANDEX_API_KEY / YANDEX_FOLDER_ID in hakaton/.env, one level up).
_load_dotenv(os.path.join(_ROOT, ".env"))
_load_dotenv(os.path.join(os.path.dirname(_ROOT), ".env"))


def env_str(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


def env_flag(name: str, default: bool = False) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def env_choice(name: str, choices, default):
    v = os.environ.get(name, default)
    return v if v in choices else default


# --- run knobs ---
RUNS_PER_QUERY = env_int("RUNS_PER_QUERY", 10)
GENSEARCH_QPS = 1                      # Yandex GenSearch hard limit: 1 req/sec
GENSEARCH_HOURLY = 1000                # ... and 1000 req/hour
BROWSER_ECHELON_RUNS = env_int("BROWSER_ECHELON_RUNS", 2)

# --- yandex gensearch ---
YANDEX_API_KEY = env_str("YANDEX_API_KEY")
YANDEX_FOLDER_ID = env_str("YANDEX_FOLDER_ID")
GENSEARCH_URL = "https://searchapi.api.cloud.yandex.net/v2/gen/search"

# --- model indirection ---
MODEL_ENDPOINT = env_str("MODEL_ENDPOINT")      # OpenAI-compatible /chat/completions
MODEL_NAME = env_str("MODEL_NAME", "stub")
MODEL_API_KEY = env_str("MODEL_API_KEY")


def render_prompt(template: str, **kw) -> str:
    """Trivial {{name}} substitution — enough for our prompt files, no Jinja."""
    out = template
    for k, v in kw.items():
        out = out.replace("{{" + k + "}}", str(v))
    return out


def load_prompt(name: str, **kw) -> str:
    with open(os.path.join(_ROOT, "prompts", name), encoding="utf-8") as fh:
        return render_prompt(fh.read(), **kw)


def call_model(system: str, user: str,
               fallback: Optional[Callable[[str, str], str]] = None) -> str:
    """One indirection for every model call. If MODEL_ENDPOINT is set, POST an
    OpenAI-compatible request; otherwise use the provided deterministic fallback
    (so tests and offline runs never touch the network)."""
    if not MODEL_ENDPOINT:
        return fallback(system, user) if fallback else ""
    body = json.dumps({
        "model": MODEL_NAME,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "temperature": 0.2,
    }).encode()
    req = urllib.request.Request(MODEL_ENDPOINT, data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {MODEL_API_KEY}"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    return data["choices"][0]["message"]["content"]
