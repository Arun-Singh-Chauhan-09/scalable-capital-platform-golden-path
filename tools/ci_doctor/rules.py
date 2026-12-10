"""Known CI/CD failures. Order matters: specific rules before general ones."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    id: str
    pattern: re.Pattern
    title: str
    fix: str
    owner: str  # "service team" or "platform team"


@dataclass(frozen=True)
class Match:
    rule: Rule
    line_no: int
    line: str
    detail: str = ""


def _r(p: str) -> re.Pattern:
    return re.compile(p, re.IGNORECASE | re.MULTILINE)


RULES: list[Rule] = [
    Rule("npm-lock-mismatch",
         _r(r"npm ci` can only install packages when your package\.json and package-lock\.json"),
         "package.json and package-lock.json are out of sync",
         "Run `npm install` locally, commit the updated package-lock.json.",
         "service team"),
    Rule("npm-eresolve", _r(r"\bERESOLVE\b"),
         "npm could not resolve a dependency version conflict",
         "Align the conflicting peer dependency versions; avoid --legacy-peer-deps as a permanent fix.",
         "service team"),
    Rule("node-tests", _r(r"^\S*\s*(?:✖ failing tests:|fail [1-9]\d*$)|npm (?:ERR!|error) Test failed"),
         "Unit tests failed",
         "Run `npm test` locally; the failing test names are listed above this line in the log.",
         "service team"),
    Rule("maven-build", _r(r"^\[ERROR\] BUILD FAILURE|^\[INFO\] BUILD FAILURE"),
         "Maven build failed",
         "Scroll up to the first [ERROR] line; run `mvn -e verify` locally.",
         "service team"),
    Rule("gradle-build", _r(r"FAILURE: Build failed with an exception"),
         "Gradle build failed",
         "Check the 'What went wrong' section; run `./gradlew build --stacktrace` locally.",
         "service team"),
    Rule("oom", _r(r"exit code 137|JavaScript heap out of memory|\bKilled$"),
         "Process ran out of memory (exit 137 / OOM kill)",
         "Raise memory for the job or container, or reduce test parallelism; 137 is not a code bug.",
         "platform team"),
    Rule("docker-rate-limit", _r(r"toomanyrequests: You have reached your pull rate limit"),
         "Docker Hub pull rate limit",
         "Pull base images through the ECR pull-through cache instead of Docker Hub.",
         "platform team"),
    Rule("trivy-critical", _r(r"Total: \d+ \(.*CRITICAL: [1-9]\d*"),
         "Image scan found CRITICAL vulnerabilities",
         "Update the base image or the affected package; the table above lists the CVEs and fixed versions.",
         "service team"),
    Rule("oidc-assume-role", _r(r"Not authorized to perform sts:AssumeRoleWithWebIdentity"),
         "GitHub OIDC could not assume the AWS deploy role",
         "The role's trust policy doesn't allow this repo/branch/environment (`sub` claim). "
         "Check the workflow's environment matches the github-oidc module's allowed subjects.",
         "platform team"),
    Rule("aws-access-denied", _r(r"is not authorized to perform: (\S+)|AccessDenied"),
         "AWS denied an API call",
         "The deploy role is missing a permission. Ask the platform team to add it to the role "
         "(least privilege: the exact action and resource, not a wildcard).",
         "platform team"),
    Rule("terraform-lock", _r(r"Error acquiring the state lock"),
         "Terraform state is locked by another run",
         "Wait for the other run to finish. Only use `terraform force-unlock` if that run is dead.",
         "service team"),
    Rule("ecs-circuit-breaker", _r(r"circuit breaker"),
         "ECS deployment circuit breaker stopped the rollout and rolled back",
         "New tasks failed to become healthy. Check the stopped tasks' reason and the service logs "
         "(often: crash on start, wrong port, failing health check).",
         "service team"),
    Rule("ecs-not-stable", _r(r"not in the state servicesStable|ServicesStable.*(timed out|failed)"),
         "ECS service did not become stable in time",
         "Tasks are starting but not passing health checks. Check target group health and container logs.",
         "service team"),
]


def classify(log: str) -> list[Match]:
    lines = log.splitlines()
    found: list[Match] = []
    seen: set[str] = set()
    for rule in RULES:
        if rule.id in seen:
            continue
        for i, line in enumerate(lines, start=1):
            m = rule.pattern.search(line)
            if m:
                detail = m.group(1) if m.groups() and m.group(1) else ""
                found.append(Match(rule, i, line.strip()[:200], detail))
                seen.add(rule.id)
                break
    # Name the failing tests instead of making people scroll.
    names = sorted({ln.strip()[2:].split(" (")[0] for ln in lines
                    if ln.strip().startswith("✖ ") and "failing tests" not in ln})
    found = [Match(f.rule, f.line_no, f.line, ", ".join(names)) if f.rule.id == "node-tests" and names else f
             for f in found]
    # A specific AWS rule already explains AccessDenied lines.
    if "oidc-assume-role" in seen:
        found = [f for f in found if f.rule.id != "aws-access-denied"]
    return found
