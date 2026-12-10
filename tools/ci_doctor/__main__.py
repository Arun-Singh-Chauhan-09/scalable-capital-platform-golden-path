"""python -m tools.ci_doctor failed-job.log > comment.md

Always exits 0: it gives advice, it never blocks a pipeline.
"""

from __future__ import annotations

import argparse
import os
import sys

from . import llm
from .redact import redact
from .rules import classify


def report(log: str, api_key: str | None = None, transport=None) -> str:
    clean, counts = redact(log)
    matches = classify(clean)
    out = ["### ci-doctor"]

    if matches:
        for m in matches:
            out.append(f"**{m.rule.title}** (owner: {m.rule.owner})")
            out.append(f"- Evidence (line {m.line_no}): `{m.line}`")
            if m.detail:
                out.append(f"- Detail: `{m.detail}`")
            out.append(f"- Fix: {m.rule.fix}")
            out.append("")
    elif api_key:
        kwargs = {"transport": transport} if transport else {}
        try:
            text = llm.explain(clean, api_key, **kwargs)
            out.append("No known pattern matched. AI explanation (check it before acting):")
            out.append("")
            out.append(text or "_The model returned no text._")
        except Exception as exc:  # advice tool: never fail the pipeline
            out.append(f"No known pattern matched, and the AI explanation failed: {type(exc).__name__}.")
    else:
        out.append("No known pattern matched. Set `CI_DOCTOR_API_KEY` to get an AI explanation, "
                   "or ask in #platform-help with a link to this run.")

    if counts:
        total = sum(counts.values())
        kinds = ", ".join(f"{k} x{v}" for k, v in sorted(counts.items()))
        out.append("")
        out.append(f"> :warning: {total} secret(s) found in this log and redacted ({kinds}). "
                   f"Rotate them: anything printed in a CI log should be treated as leaked.")
    return "\n".join(out).rstrip() + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ci-doctor")
    p.add_argument("log", help="path to the failed job's log, or - for stdin")
    args = p.parse_args(argv)
    if args.log == "-":
        log = sys.stdin.read()
    else:
        with open(args.log, encoding="utf-8", errors="replace") as fh:
            log = fh.read()
    sys.stdout.write(report(log, os.environ.get("CI_DOCTOR_API_KEY")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
