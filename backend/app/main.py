import importlib.util
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.modules.identity.errors import IdentityError
from app.modules.identity.router import router as identity_router

API_V1_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    app = FastAPI(
        title="Blanket Run - Warm Chain",
        version="1.0.0",
    )

    @app.middleware("http")
    async def attach_correlation_id(request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-ID") or f"corr-{uuid4()}"
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        return response

    @app.exception_handler(IdentityError)
    async def handle_identity_error(request: Request, exc: IdentityError):
        correlation_id = getattr(request.state, "correlation_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_payload(correlation_id=correlation_id),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        correlation_id = getattr(request.state, "correlation_id", None)
        errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "details": {"errors": errors},
                    "correlation_id": correlation_id,
                }
            },
        )

    def _health_payload() -> dict[str, str]:
        db_provider_available = importlib.util.find_spec("app.core.database") is not None
        return {
            "status": "ok",
            "database": "provider_available" if db_provider_available else "not_configured",
        }

    @app.get("/health", tags=["Health"])
    def health_root() -> dict[str, str]:
        return _health_payload()

    @app.get(f"{API_V1_PREFIX}/health", tags=["Health"])
    def health_v1() -> dict[str, str]:
        return _health_payload()

    app.include_router(identity_router, prefix=API_V1_PREFIX)
    return app


app = create_app()
