# AUI DevOps practice application

A minimal FastAPI application for practicing DevOps workflows. Requires Python
3.10 or newer. Run the following commands from the project root.

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Visit http://127.0.0.1:8000. Interactive API documentation is available at
http://127.0.0.1:8000/docs. The local development server uses HTTP on loopback;
HTTPS configuration for deployment is a future infrastructure task.

| Endpoint | Response |
| --- | --- |
| `GET /` | `{"message": "Welcome to the AUI DevOps application!"}` |
| `GET /healthcheck` | `{"status": "ok"}` |
| `GET /version` | `{"version": "0.1.0"}` |
| `POST /echo` | The submitted JSON payload |

```bash
curl -X POST http://127.0.0.1:8000/echo \
  -H 'Content-Type: application/json' \
  -d '{"message": "hello"}'
```

The application version is defined in `app/main.py`. Direct dependencies are
pinned in `requirements.txt`; pytest and HTTPX support endpoint testing.

## Test

```bash
python -m pytest -q
```

Tests exercise all endpoints, JSON round trips, and invalid JSON rejection.

## Docker

Build the image from the project root:

```bash
docker build -t aui-devops:local .
docker run --rm --name aui-devops-local \
  --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  -p 127.0.0.1:8000:8000 aui-devops:local
```

Use the endpoint examples above to test it, then stop it with Ctrl+C.
The HTTP binding is restricted to local development on loopback. Deployment
must provide HTTPS through a later ingress/TLS configuration before public access.

The image runs Uvicorn without reload as UID/GID 10001, keeps application code
root-owned, and installs only `requirements-runtime.txt`. The existing
`requirements.txt` includes those runtime dependencies plus test dependencies.
The build context allows only the Dockerfile, runtime requirements, and application
Python files, excluding credentials, Git history, tests, and local environments.
A Docker health check calls `/healthcheck`; Kubernetes probes will be configured
separately in the deployment manifests.

`/app/injected` is reserved for the later file-injection pipeline. With a read-only
root filesystem it will require a writable volume mounted there. Injected Pod files
are ephemeral; production alternatives include ConfigMaps, Secrets, and persistent
volumes according to the data's sensitivity and lifetime.

Reproducibility limitation: direct dependencies are pinned, but transitive packages
and the `python:3.12-slim` base tag can change. Lock dependencies and pin a reviewed
base-image digest before final submission, with a process for security updates.

## Requirements checklist

- [x] Welcome, healthcheck, version, and echo endpoints
- [x] Automated endpoint tests
- [x] Dependency file and local setup instructions
- [x] Dockerfile, restricted build context, and local container verification
- [ ] Kubernetes, Terraform, and Jenkins
- [ ] HTTPS deployment and submission evidence

## Decisions and progress

- Provider: AWS, confirmed by the user; use the existing FastAPI application.
- Cost approach: implement and validate locally before provisioning cloud resources.
- Docker stage: application source unchanged; runtime and test requirements separated.
- Cloud provisioning remains deferred. Every Terraform apply needs separate explicit
  approval, including the exact command and reviewed plan. Kubernetes mutations and
  Helm installation/upgrade also require approval under `AGENTS.md`.

- Infrastructure design confirmed: single EC2 K3s node in `il-central-1`.
  Terraform configuration, deployment instructions, DNS/TLS prerequisites, costs,
  and the remaining checklist are in [infrastructure/terraform](infrastructure/terraform/README.md).
  DNS and Let's Encrypt installation remain deferred until a domain is available.

Verification on 2026-11-03: the Docker image built successfully; existing endpoint
tests passed (11 tests, one dependency deprecation warning). Tests required execution
outside the sandbox after the sandboxed run stalled.
The temporary container smoke test also passed for all four endpoints while running
as UID 10001 with a read-only filesystem, all capabilities dropped, and privilege
escalation disabled. It confirmed pytest was absent from the runtime image and
removed the temporary container on exit. `git diff --check` passed.
