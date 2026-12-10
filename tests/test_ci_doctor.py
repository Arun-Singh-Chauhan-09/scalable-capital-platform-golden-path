import json

from tools.ci_doctor import llm
from tools.ci_doctor.__main__ import report
from tools.ci_doctor.redact import redact
from tools.ci_doctor.rules import classify


def ids(log):
    return [m.rule.id for m in classify(log)]


# --- rules --------------------------------------------------------------------

def test_node_test_failure():
    assert ids("ℹ pass 5\nℹ fail 1\n✖ failing tests:\n") == ["node-tests"]


def test_node_failure_names_the_tests():
    log = "✖ rejects bad isin (3ms)\nℹ fail 1\n✖ failing tests:\n✖ rejects bad isin (3ms)\n"
    m = classify(log)
    assert m[0].detail == "rejects bad isin"


def test_lockfile_mismatch_beats_generic_failure():
    log = "npm error `npm ci` can only install packages when your package.json and package-lock.json are in sync"
    assert ids(log) == ["npm-lock-mismatch"]


def test_oom_is_platform_problem():
    m = classify("Error: Process completed with exit code 137.")
    assert m[0].rule.id == "oom" and m[0].rule.owner == "platform team"


def test_oidc_hides_generic_access_denied():
    log = ("Error: Could not assume role with OIDC: Not authorized to perform sts:AssumeRoleWithWebIdentity\n"
           "AccessDenied")
    assert ids(log) == ["oidc-assume-role"]


def test_access_denied_captures_action():
    m = classify("User: arn:aws:sts::1:assumed-role/deploy is not authorized to perform: ecs:UpdateService on resource")
    assert m[0].rule.id == "aws-access-denied" and m[0].detail == "ecs:UpdateService"


def test_trivy_critical_only():
    assert ids("Total: 3 (UNKNOWN: 0, LOW: 1, MEDIUM: 2, HIGH: 0, CRITICAL: 0)") == []
    assert ids("Total: 4 (UNKNOWN: 0, LOW: 1, MEDIUM: 2, HIGH: 0, CRITICAL: 1)") == ["trivy-critical"]


def test_circuit_breaker():
    assert ids("Error: Deployment failed: ECS Deployment Circuit Breaker was triggered") == ["ecs-circuit-breaker"]


def test_java_builds():
    assert ids("[ERROR] BUILD FAILURE") == ["maven-build"]
    assert ids("FAILURE: Build failed with an exception.") == ["gradle-build"]


# --- redaction ------------------------------------------------------------------

def test_redacts_aws_keys_and_tokens():
    log = ("AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE\n"
           "aws_secret_access_key = wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY\n"
           "Authorization: Bearer abcdefghijklmnopqrstuvwxyz0123456789\n"
           "git clone https://ci:ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789@github.com/org/repo\n"
           "DB_PASSWORD=hunter2hunter2\n")
    clean, counts = redact(log)
    for secret in ("AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI", "abcdefghijklmnop", "ghp_ABCD", "hunter2"):
        assert secret not in clean
    assert counts["aws-access-key-id"] == 1 and counts["aws-secret"] == 1


def test_private_key_block():
    clean, counts = redact("x\n-----BEGIN RSA PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----\ny")
    assert "MIIabc" not in clean and counts == {"private-key": 1}


def test_normal_log_untouched():
    log = "npm test\nℹ pass 6\nℹ fail 0\n"
    assert redact(log) == (log, {})


# --- report + llm -----------------------------------------------------------------

def test_rule_match_does_not_call_llm():
    def boom(*a):
        raise AssertionError("LLM must not be called when a rule matched")

    out = report("Error: Process completed with exit code 137.", api_key="k", transport=boom)
    assert "out of memory" in out


def test_unknown_failure_sends_only_redacted_tail():
    sent = {}

    def fake(url, headers, body):
        sent["body"] = json.loads(body)
        return {"content": [{"type": "text", "text": "The migration script exited 2."}]}

    log = "\n".join(f"line {i}" for i in range(500)) + "\nAKIAIOSFODNN7EXAMPLE\nsomething odd happened"
    out = report(log, api_key="k", transport=fake)
    prompt = sent["body"]["messages"][0]["content"]
    assert "AKIAIOSFODNN7EXAMPLE" not in prompt
    assert "line 10\n" not in prompt  # only the tail is sent
    assert "The migration script exited 2." in out
    assert "secret(s) found" in out


def test_llm_failure_never_breaks_pipeline():
    def down(*a):
        raise TimeoutError

    out = report("weird unknown failure", api_key="k", transport=down)
    assert "AI explanation failed: TimeoutError" in out


def test_no_key_no_llm():
    assert "CI_DOCTOR_API_KEY" in report("weird unknown failure")


def test_tail():
    assert llm.tail("a\nb\nc", 2) == "b\nc"
