"""Minimal HTTP endpoints for practicing DevOps workflows."""

from typing import Annotated, Any
from time import perf_counter

from fastapi import Body, FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

VERSION = "0.1.0"

app = FastAPI(title="AUI DevOps Application", version=VERSION)

REQUESTS = Counter("aui_http_requests_total", "Completed HTTP requests", ["method", "route", "status"])
DURATION = Histogram("aui_http_request_duration_seconds", "HTTP response latency", ["method", "route"])


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    start = perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    # Templates avoid unbounded labels from URLs, query strings, and unknown paths.
    path = route.path if route else "unmatched"
    if path != "/metrics":
        method = request.method if request.method in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"} else "OTHER"
        REQUESTS.labels(method, path, str(response.status_code)).inc()
        DURATION.labels(method, path).observe(perf_counter() - start)
    return response


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.get("/")
def welcome() -> dict[str, str]:
    return {"message": "Welcome to the AUI DevOps application!"}


@app.get("/healthcheck")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/version")
def version() -> dict[str, str]:
    return {"version": VERSION}


@app.post("/echo")
def echo(payload: Annotated[Any, Body()] = None) -> Any:
    return payload
