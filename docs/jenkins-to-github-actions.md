# Moving a service from Jenkins to GitHub Actions

Both paths run the same stages, so a team can switch without changing what
"green" means. Run both in parallel for a week, compare, then delete the Jenkinsfile.

| Jenkins (`serviceCi` shared library) | GitHub Actions (`service-ci.yml` + `deploy-ecs.yml`) |
|---|---|
| `@Library('platform') _` + `serviceCi(...)` | `uses: ./.github/workflows/service-ci.yml` |
| agent label `arm64 && docker` | `runs-on: ubuntu-24.04-arm` |
| `timeout(30 min)` | `timeout-minutes` on every job |
| `disableConcurrentBuilds(abortPrevious: true)` | `concurrency` + `cancel-in-progress` on PRs |
| `withAWS(role: ...)` from the agent's instance role | GitHub OIDC → `configure-aws-credentials` (no stored keys) |
| credentials in the Jenkins store | none for AWS; `secrets.*` only for third-party keys |
| `trivy image --exit-code 1` | `aquasecurity/trivy-action`, same flags |
| `archiveArtifacts sbom.cdx.json` | `actions/upload-artifact` (30-day retention) |
| `post { failure { ci-doctor } }` | `ci-doctor.yml` comments on the PR |
| manual approval with `input` | GitHub environment `production` with required reviewers |

## Steps for a team

1. Add `.github/workflows/<service>.yml` (copy `orders-api.yml`, change three names).
2. In AWS, add the repo's environments to `allowed_subjects` of the `github-oidc` module
   (platform team reviews this: it is the trust boundary).
3. Create GitHub environments `staging` and `production`; set `AWS_DEPLOY_ROLE_ARN`
   and `ECS_CLUSTER` as environment variables; add reviewers to `production`.
4. Set the repo variable `AWS_DEPLOY_ENABLED=true`.
5. Watch one deploy go through both systems, then remove the Jenkins job.

## Things that bite during migration

- **OIDC `sub` mismatch.** A job without `environment:` presents `ref:refs/heads/main`,
  not `environment:staging`, and AssumeRole fails. ci-doctor recognises the error.
- **Docker layer cache.** Jenkins agents keep a local cache; Actions runners don't.
  Use `cache-from/cache-to: type=gha` or the first builds are slow.
- **Secrets in logs.** Jenkins masks credentials it knows about; anything else printed
  is visible in both systems. Gitleaks runs on every PR, and ci-doctor redacts logs.
