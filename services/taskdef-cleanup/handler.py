"""Nightly Lambda: deregister old ECS task definition revisions.

Every deploy registers a new revision, so busy services collect thousands. Old
revisions make rollbacks and audits harder to read. Keep the newest KEEP per
family (rollback targets) and deregister the rest. Deregistered revisions can
still be described, so the audit trail stays intact.

Runs with DRY_RUN=true until someone has read its output once.
"""

from __future__ import annotations

import json
import os


def plan(arns: list[str], keep: int) -> list[str]:
    """arns: ACTIVE revisions of one family. Returns the ones to deregister."""
    by_rev = sorted(arns, key=lambda a: int(a.rsplit(":", 1)[1]), reverse=True)
    return by_rev[keep:]


def run(ecs, keep: int, dry_run: bool, families: list[str]) -> dict:
    result = {"dry_run": dry_run, "keep": keep, "deregistered": {}}
    for family in families:
        arns, token = [], None
        while True:
            kwargs = {"familyPrefix": family, "status": "ACTIVE"}
            if token:
                kwargs["nextToken"] = token
            page = ecs.list_task_definitions(**kwargs)
            # familyPrefix is a prefix match: keep only this exact family.
            arns += [a for a in page.get("taskDefinitionArns", []) if a.split("/")[-1].rsplit(":", 1)[0] == family]
            token = page.get("nextToken")
            if not token:
                break
        old = plan(arns, keep)
        if not dry_run:
            for arn in old:
                ecs.deregister_task_definition(taskDefinition=arn)
        result["deregistered"][family] = old
    return result


def handler(event, context):
    import boto3  # available in the Lambda runtime

    keep = int(os.environ.get("KEEP", "10"))
    dry_run = os.environ.get("DRY_RUN", "true").lower() != "false"
    families = [f for f in os.environ.get("FAMILIES", "").split(",") if f]
    result = run(boto3.client("ecs"), keep, dry_run, families)
    print(json.dumps(result))
    return result
