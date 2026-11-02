# AUI DevOps Assignment — Codex Project Instructions

## Project Objective
Implement the AUI DevOps take-home assignment as a secure, reproducible learning project. The original assignment in docs/assignment.pdf is the source of truth. Do not invent requirements.

## Assignment Requirements
- Provision a Kubernetes cluster and required cloud infrastructure using Terraform or Pulumi. AWS is allowed; confirm the cloud provider before implementation.
- Containerize the existing application with a Dockerfile. Inspect its requirements first. Do not change application source code without permission.
- Install Jenkins and implement three pipelines:
  1. On PR merge, build a Docker image, push to a private Docker Hub repository, and deploy to the Kubernetes namespace devops.
  2. Parameterized pipeline to change replica count and optionally update the image tag.
  3. Parameterized pipeline to inject user-supplied file content into deployment Pods.
- Expose Jenkins and the application over HTTPS only.
- Prepare IaC files, Kubernetes YAML, Dockerfile, Jenkins pipelines, successful execution logs, REST API screenshots, and deployment evidence.
- Follow security best practices.
- Optional bonuses: dynamic Jenkins agents, Kubernetes autoscaling with load testing, and monitoring.

## Working Style
- Respond in concise, clear English.
- Explain important technical decisions and trade-offs briefly.
- Work incrementally: inspect, plan, request approval, implement, test, and review.
- Before substantial changes, present the plan and acceptance criteria.
- Do not make unrelated changes or add unnecessary complexity.
- Keep a requirements checklist and document decisions and progress.
- Never claim tests passed unless they were actually executed.

## Mandatory Terraform Approval Rule
- NEVER execute terraform apply without explicit user approval for that exact execution, EVERY TIME.
- This includes terraform apply -auto-approve, saved plans, scripts, Makefiles, CI/CD pipelines, and indirect execution.
- Before requesting approval, present:
  - Terraform plan summary
  - Resources to create, modify, or delete
  - Potential costs
  - Target AWS account, region, and workspace
  - Exact command to be executed
- Approval for an earlier apply does not authorize another apply.
- Silence or general permission is not approval.
- NEVER bypass this rule.

## Infrastructure and Git Safety
- Do not execute terraform destroy or other infrastructure-changing operations without explicit approval.
- Require approval for kubectl apply/delete and Helm install/upgrade.
- Never commit secrets, credentials, private keys, kubeconfig contents, or Terraform state.
- Use least-privilege IAM/RBAC and appropriate secret management.
- Never commit, push, force-push, or execute destructive Git commands without approval.
- Explain potential cloud costs before provisioning resources.

## Verification
- Prefer safe checks such as terraform fmt -check, terraform validate, tests, Docker builds, and YAML validation.
- Review terraform plan before requesting approval for apply.
- Report files changed, tests performed, results, risks, and next steps.
- Keep changes small and reviewable.
- Document that direct file injection into Pods is ephemeral and identify safer production alternatives.
