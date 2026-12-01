"""A public process liveness check, not production readiness."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    mode: Literal["synthetic"] = "synthetic"


def create_app() -> FastAPI:
    app = FastAPI(
        title="ParallelVPN synthetic development",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.get("/healthz", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    return app
