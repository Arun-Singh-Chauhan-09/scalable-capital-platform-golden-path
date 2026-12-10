import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "handler", Path(__file__).resolve().parents[1] / "services/taskdef-cleanup/handler.py")
handler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(handler)

ARN = "arn:aws:ecs:eu-central-1:1:task-definition/{}:{}"


class FakeECS:
    def __init__(self, arns):
        self.arns = arns
        self.deregistered = []

    def list_task_definitions(self, familyPrefix, status, nextToken=None):
        # two pages, to prove pagination works
        half = len(self.arns) // 2
        if nextToken is None:
            return {"taskDefinitionArns": self.arns[:half], "nextToken": "p2"}
        return {"taskDefinitionArns": self.arns[half:]}

    def deregister_task_definition(self, taskDefinition):
        self.deregistered.append(taskDefinition)


def test_keeps_newest_by_revision_number_not_string_order():
    arns = [ARN.format("orders-api", r) for r in (1, 2, 9, 10, 11)]
    assert handler.plan(arns, keep=2) == [ARN.format("orders-api", 9), ARN.format("orders-api", 2),
                                          ARN.format("orders-api", 1)]


def test_dry_run_changes_nothing():
    ecs = FakeECS([ARN.format("orders-api", r) for r in range(1, 21)])
    out = handler.run(ecs, keep=10, dry_run=True, families=["orders-api"])
    assert len(out["deregistered"]["orders-api"]) == 10
    assert ecs.deregistered == []


def test_prefix_match_does_not_touch_other_family():
    arns = [ARN.format("orders-api", r) for r in range(1, 5)]
    arns += [ARN.format("orders-api-worker", r) for r in range(1, 5)]
    ecs = FakeECS(arns)
    handler.run(ecs, keep=1, dry_run=False, families=["orders-api"])
    assert all("orders-api-worker" not in a for a in ecs.deregistered)
    assert len(ecs.deregistered) == 3
