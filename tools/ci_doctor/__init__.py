"""ci-doctor: explain a failed CI run in the pull request, so developers can fix it themselves.

Two layers:
1. Known failures are matched by rules (deterministic, tested, free). Each rule says
   what happened, how to fix it, and whether it's the service team's or the platform team's problem.
2. Unknown failures go to an LLM, but only after secrets are redacted and only the
   tail of the log is sent. Without an API key, the tool still runs on rules alone.
"""
