"""Remove secrets from a log before it leaves the CI runner.

A fintech can't send raw build logs to an external API: logs leak tokens, keys
and connection strings more often than anyone admits. This runs before the LLM
call and before anything is posted to the pull request.
"""

from __future__ import annotations

import re

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S)),
    ("aws-access-key-id", re.compile(r"\b(AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("aws-secret", re.compile(r"(?i)(aws_secret_access_key|secret_access_key|aws_session_token)(\s*[=:]\s*)\S+")),
    ("github-token", re.compile(r"\b(ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("bearer", re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9\-._~+/]{20,}=*")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("url-credentials", re.compile(r"(\w+://)[^/\s:@]+:[^/\s@]+@")),
    ("password-assignment", re.compile(
        r"(?i)\b([A-Za-z0-9_]*(?:password|passwd|pwd|secret|token|api_key|apikey))"
        r"(\s*[=:]\s*)(['\"]?)[^\s'\"]{6,}\3"
    )),
]


def redact(text: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}

    def sub(name: str, pattern: re.Pattern, s: str) -> str:
        def repl(m: re.Match) -> str:
            counts[name] = counts.get(name, 0) + 1
            if name in ("aws-secret", "password-assignment"):
                return f"{m.group(1)}{m.group(2)}[REDACTED:{name}]"
            if name == "bearer":
                return f"{m.group(1)} [REDACTED:{name}]"
            if name == "url-credentials":
                return f"{m.group(1)}[REDACTED:{name}]@"
            return f"[REDACTED:{name}]"
        return pattern.sub(repl, s)

    for name, pattern in PATTERNS:
        text = sub(name, pattern, text)
    return text, counts
