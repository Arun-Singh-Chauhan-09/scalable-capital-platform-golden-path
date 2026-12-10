# Drill 04: a release crashes on start. Does production stay up?

## Break it

Ship an image that listens on the wrong port (`PORT=9090` while the target group
health-checks 8080). Tests pass, because the bug is in configuration, not code.

## What should happen

1. `deploy-ecs.yml` registers the new task definition and updates the service.
2. ECS starts new tasks next to the old ones (`minimum_healthy_percent = 100`,
   `maximum_percent = 200`), so the old version keeps serving traffic.
3. The new tasks fail ALB health checks and are replaced. After repeated failures the
   **deployment circuit breaker** marks the deployment failed and **rolls back**
   to the last good task definition.
4. The deploy step fails. ci-doctor posts:

```
### ci-doctor
**ECS deployment circuit breaker stopped the rollout and rolled back** (owner: service team)
- Evidence (line 1): `Error: Deployment failed: ECS Deployment Circuit Breaker was triggered`
- Fix: New tasks failed to become healthy. Check the stopped tasks' reason and the service logs (often: crash on start, wrong port, failing health check).
```

(ci-doctor output is real, from that error line; the exact wording AWS prints
should be checked on the first real run.)

5. Production never sees the release, because `production` only runs after
   `staging` succeeds and uses the same image digest.

## What I saw on AWS

TODO: not deployed yet. Run with the example stack and paste the ECS service events.
