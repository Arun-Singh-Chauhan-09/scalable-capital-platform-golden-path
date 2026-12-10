# Drill 03: a deploy can't assume the AWS role

## Break it

A team copies the workflow but forgets `environment: staging` on the publish job.
GitHub's OIDC token then says `sub = repo:OWNER/REPO:ref:refs/heads/main`, but the
role only trusts `repo:OWNER/REPO:environment:staging`.

## What ci-doctor posts (real output, from the error line configure-aws-credentials prints)

```
### ci-doctor
**GitHub OIDC could not assume the AWS deploy role** (owner: platform team)
- Evidence (line 2): `Error: Could not assume role with OIDC: Not authorized to perform sts:AssumeRoleWithWebIdentity`
- Fix: The role's trust policy doesn't allow this repo/branch/environment (`sub` claim). Check the workflow's environment matches the github-oidc module's allowed subjects.
```

This one is marked **platform team**, because the trust policy is ours.

## The tempting wrong fix

"Just allow `repo:OWNER/*`". Then any repo in the organisation, and any branch,
could deploy to production. The `github-oidc` module refuses wildcards at plan time:

```hcl
validation {
  condition = ... can(regex("^repo:[^/*]+/[^/*:]+:(environment|ref):[^*]+$", s))
  error_message = "Each subject must be repo:OWNER/REPO:environment:NAME or ..."
}
```

(Validation rule shown from the module; not yet run against a real plan.)

## Right fix

Add `environment: staging` to the job. The environment is also where production
reviewers are configured, so the trust boundary and the approval live in one place.
