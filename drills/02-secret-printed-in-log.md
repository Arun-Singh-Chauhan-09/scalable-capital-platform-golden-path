# Drill 02: a script prints a database password and an AWS key into the CI log

## Break it

A migration script logs its connection string "for debugging", and someone runs
`env` in a step. The job then fails for an unrelated reason.

Log (constructed for the drill; the key is AWS's documented example key):

```
> node scripts/migrate.js
connecting with DATABASE_URL=postgres://app:S3cr3tPassw0rd@db.internal:5432/orders
export AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
migration 0042 failed: relation "orders_v2" already exists
Error: Process completed with exit code 2.
```

## What ci-doctor does (real output)

```
### ci-doctor
No known pattern matched. Set `CI_DOCTOR_API_KEY` to get an AI explanation, or ask in #platform-help with a link to this run.

> :warning: 2 secret(s) found in this log and redacted (aws-access-key-id x1, url-credentials x1). Rotate them: anything printed in a CI log should be treated as leaked.
```

1. **Redaction runs first**, before rule matching, before the LLM call and before
   anything is posted to the PR. The password and the key never leave the runner
   through ci-doctor.
2. **No rule matches** this failure (a database migration conflict), so with
   `CI_DOCTOR_API_KEY` set, only the redacted last 150 lines would go to the LLM.
   Without a key it says so and points to the help channel.
3. **It tells you to rotate.** Redacting our comment doesn't un-print the original
   log, which anyone with read access to the repo can open.

## Prevent it next time

- Gitleaks runs on every PR (`secret-scan` job in `service-ci.yml`) and catches
  secrets committed to the code.
- Secrets reach containers through the ECS task definition's `secrets` block
  (Secrets Manager / SSM), never through plain environment variables
  (`ecs-service` module), so there is less to print by accident.
