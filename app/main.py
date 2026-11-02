"""Minimal HTTP endpoints for practicing DevOps workflows."""

from typing import Annotated, Any

from fastapi import Body, FastAPI

VERSION = "0.1.0"

app = FastAPI(title="AUI DevOps Application", version=VERSION)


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
