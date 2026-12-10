# scalable-capital-platform-golden-path

> Personal proof-of-work project by Arun Singh Chauhan, written for an application
> to the (Senior) Cloud Site Reliability Engineer (Platform) role at Scalable Capital.
> Not affiliated with, endorsed by, or based on any internal information of
> Scalable Capital. Account ids and names are examples.

A **golden path** for service teams on AWS: write about 15 lines of workflow and
get tested, scanned, signed-off deploys to ECS Fargate, with security and cost
defaults the team doesn't have to think about. When CI fails, an AI-assisted tool
explains why on the pull request, after redacting secrets.

The platform team owns the building blocks; service teams own their services.

## How a change flows

```
developer pushes services/orders-api (Node.js)
        │
        ▼
orders-api.yml  ── ~15 lines, written by the team
        │ uses
        ▼
service-ci.yml (platform-owned, reusable)
  npm ci → lint → test → npm audit ─┐
  gitleaks secret scan ─────────────┤
                                    ▼
  docker build on an ARM runner → Trivy (fail on CRITICAL) → SBOM
        │ main only, once AWS is wired up
        ▼
  publish: GitHub OIDC → ECR push (immutable tag) → image@sha256 digest
        │
        ▼
deploy-ecs.yml → staging → (reviewer approves) → production, same digest
  render task definition with the new image → update service → wait for stable
  ECS circuit breaker rolls back automatically if new tasks never get healthy

any failure ──▶ ci-doctor.yml: fetch log → redact secrets → known rule? explain
                                              └─ unknown? ask an LLM (redacted tail only)
                                              → comment on the PR
```

## What's in it

| Part | What it does |
|---|---|
| `services/orders-api/` | Sample Node.js 22 service with no dependencies: input validation, body size limit, graceful shutdown. Multi-stage, non-root Dockerfile. |
| `.github/workflows/service-ci.yml` | Reusable: test, audit, secret scan, ARM image build, Trivy, SBOM, OIDC publish. |
| `.github/workflows/deploy-ecs.yml` | Reusable: deploys an image by digest to ECS, waits for stability, never cancels a running deploy. |
| `.github/workflows/orders-api.yml` | What a team writes: staging, then production with approval. |
| `.github/workflows/ci-doctor.yml` | Explains failed runs on the PR. |
| `tools/ci_doctor/` | Python: secret redaction, 13 rules for known failures (npm, Maven, Gradle, OOM, Trivy, OIDC, IAM, Terraform lock, ECS rollback), LLM fallback. |
| `terraform/modules/ecs-service` | Fargate service, ALB rule, autoscaling, circuit breaker, Spot, scale-to-zero. |
| `terraform/modules/github-oidc` | OIDC provider and a deploy role that trusts exact repo and environment subjects only. |
| `terraform/modules/lambda-function` | ARM64 Lambda with versions, a `live` alias, a concurrency cap and tracing. |
| `terraform/examples/orders-api` | A team's whole stack: ECR, cluster, service, nightly cleanup Lambda, CI role. |
| `services/taskdef-cleanup/` | Lambda that deregisters old ECS task definition revisions (dry-run by default). |
| `jenkins/vars/serviceCi.groovy` | The same stages as a Jenkins shared library, for teams still on Jenkins. |
| `docs/jenkins-to-github-actions.md` | Migration guide. |
| `drills/` | Four break/fix stories. |

## Secure by default

| Where | What |
|---|---|
| CI → AWS | GitHub OIDC with 1-hour credentials; no AWS keys stored anywhere. The trust policy matches exact `sub` claims; wildcards are rejected by Terraform validation. |
| Deploy role | Push to one ECR repo, update named ECS services, and `iam:PassRole` only for those task roles and only to `ecs-tasks`. |
| Pipeline | Least-privilege `permissions` per job, `persist-credentials: false`, untrusted values passed via env (no script injection), `workflow_run` never runs PR code. |
| Supply chain | Gitleaks, `npm audit`, Trivy fails on CRITICAL, CycloneDX SBOM, build provenance, Dependabot for actions, npm, Docker and Terraform. |
| Runtime | Private subnets, no public IP, SG ingress only from the ALB, read-only root filesystem, non-root user, secrets from Secrets Manager/SSM (not env vars), ECS Exec off. |
| Data | KMS for logs and ECR, ECR scan on push, immutable tags. |
| AI tool | Redacts keys, tokens, passwords, private keys and URL credentials before any LLM call; sends only the last 150 lines; HTTPS only; never fails the pipeline. |
| Changes | CODEOWNERS on platform files; production needs a reviewer (GitHub environment). |

## Cost-effective by default

| Lever | Effect |
|---|---|
| ARM64 (Graviton) for Fargate and Lambda | Same work, lower price per vCPU/GB-second. |
| Fargate Spot in non-prod | One on-demand task as a base, the rest on Spot. |
| Scale to zero 20:00–07:00 and at weekends (non-prod) | Nothing runs when nobody is working. |
| Target-tracking autoscaling (CPU 60%) | Scale out under load, back in after. |
| Small defaults (0.25 vCPU / 512 MB) | Teams raise them with evidence, not by default. |
| Log retention 30 days, ECR lifecycle (untagged 7 days, keep 30) | Storage doesn't grow forever. |
| One KMS key per account, not per service | Each key costs about $1/month. |
| Container Insights in prod only | Paid metrics where they matter. |
| CI: npm and Docker layer cache, cancel superseded PR runs, path filters, native ARM runners | Fewer, faster runner minutes. |
| Infracost in `repo-ci` (optional) | Monthly cost of the stack on every Terraform PR. |
| Cost tags (`Service`, `Team`, `CostCenter`) via `default_tags` | Cost Explorer can show spend per team. |

## Best practices built in

- **Build once, promote the digest.** Production runs exactly the image staging tested.
- **Terraform owns the infrastructure, CI owns the image.** The service ignores
  `task_definition` drift, and deploys render a new revision from the current one.
- **Safe deploys.** 100% minimum healthy, circuit breaker with rollback, health
  checks at the container and the ALB, 30s deregistration, SIGTERM handling in the app.
- **Guardrails as code.** Variable validation (Fargate sizes, retention values,
  scaling limits, OIDC subjects) stops mistakes at plan time.
- **One workflow, many teams.** Reusable workflows and a Jenkins library with the
  same stages, so "green" means the same thing everywhere.

## Onboard a service

```yaml
jobs:
  ci:
    uses: ./.github/workflows/service-ci.yml
    with:
      service-dir: services/my-service
      image-name: my-service
      publish-environment: ${{ github.ref == 'refs/heads/main' && 'staging' || '' }}
```

Then copy the two deploy jobs from `orders-api.yml`. Full steps are in
`docs/jenkins-to-github-actions.md`.

## Run it locally

```bash
make test        # node tests (orders-api) + pytest (ci-doctor, cleanup Lambda)
make lint        # ruff incl. security rules
make doctor LOG=path/to/failed.log
```

## What is tested, and what isn't

- **Tested:** the Node.js service has 6 tests; ci-doctor and the cleanup Lambda have
  20 pytest tests (redaction, rules, LLM fallback with a fake transport, pagination).
  The drill outputs are real.
- **In CI only:** `terraform fmt/validate` on every module and the example, tflint,
  actionlint, Checkov (report-only), Gitleaks, Trivy and the ARM image build.
- **Not run yet:** nothing has been applied to a real AWS account, so the publish
  and deploy jobs are skipped until `AWS_DEPLOY_ENABLED=true` is set. The rollback
  drill's "What I saw on AWS" section is still TODO.
