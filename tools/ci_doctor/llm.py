"""Ask an LLM to explain a failure no rule recognised.

Only the redacted tail of the log is sent. The transport is injectable so tests
never touch the network.
"""

from __future__ import annotations

import json
import os
import urllib.request
from collections.abc import Callable

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = os.environ.get("CI_DOCTOR_MODEL", "claude-haiku-5-5")
TAIL_LINES = 150

PROMPT = """You are helping a developer whose CI job failed. Below is the end of the log
(secrets already redacted). In at most 5 short sentences: say what failed, the most
likely cause, and the one command or change to try first. If the log does not show
the cause, say so and say what to look at next. Do not invent details.

<log>
{log}
</log>"""

Transport = Callable[[str, dict, bytes], dict]


def _http(url: str, headers: dict, body: bytes) -> dict:
    if not url.startswith("https://"):
        raise ValueError("ci-doctor only talks to https endpoints")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")  # noqa: S310 - https checked above
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - https checked above
        return json.loads(resp.read())


def tail(log: str, n: int = TAIL_LINES) -> str:
    return "\n".join(log.splitlines()[-n:])


def explain(redacted_log: str, api_key: str, model: str = DEFAULT_MODEL, transport: Transport = _http) -> str:
    body = json.dumps({
        "model": model,
        "max_tokens": 400,
        "messages": [{"role": "user", "content": PROMPT.format(log=tail(redacted_log))}],
    }).encode()
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    data = transport(API_URL, headers, body)
    parts = [c.get("text", "") for c in data.get("content", []) if c.get("type") == "text"]
    return "\n".join(p for p in parts if p).strip()
