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

## Requirements checklist

- [x] Welcome, healthcheck, version, and echo endpoints
- [x] Automated endpoint tests
- [x] Dependency file and local setup instructions
- [ ] Docker, Kubernetes, Terraform, and Jenkins (future work)

This stage implements the application and tests only, without a database or
authentication. Infrastructure configuration is deferred to later stages.

Verification status: dependency installation was blocked by package-server DNS
resolution in the implementation environment. The pytest command was attempted
but could not start because pytest was unavailable. Run the setup and test
commands above in an environment with package access to verify the endpoints.
