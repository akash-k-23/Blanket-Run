import importlib.util
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.powertools import logger
from app.modules.custody_ledger.errors import CustodyLedgerError
from app.modules.custody_ledger.router import router as custody_ledger_router
from app.modules.identity.errors import IdentityError
from app.modules.identity.router import router as identity_router
from app.modules.inventory.errors import InventoryError
from app.modules.inventory.router import router as inventory_router
from app.modules.shelters.router import router as shelters_router
from app.shared.exceptions import AppError

API_V1_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from app.core.database import get_db, transactions_enabled
        from app.core.indexes import ensure_all_indexes

        db = get_db()
        ensure_all_indexes(db)
        logger.info(
            "Startup database check complete",
            extra={"transactions_enabled": transactions_enabled()},
        )
    except Exception as exc:
        logger.warning(
            "Skipping startup index initialization (MongoDB unavailable or unconfigured).",
            extra={"reason": str(exc)},
        )
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Blanket Run - Warm Chain",
        version="1.0.0",
        lifespan=lifespan,
    )

    try:
        cors_origins = [
            origin.strip()
            for origin in get_settings().cors_origins.split(",")
            if origin.strip()
        ]
    except Exception:
        cors_origins = ["http://localhost:5173"]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Correlation-ID"],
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

    @app.exception_handler(InventoryError)
    async def handle_inventory_error(request: Request, exc: InventoryError):
        correlation_id = getattr(request.state, "correlation_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_payload(correlation_id=correlation_id),
        )

    @app.exception_handler(CustodyLedgerError)
    async def handle_custody_ledger_error(request: Request, exc: CustodyLedgerError):
        correlation_id = getattr(request.state, "correlation_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_payload(correlation_id=correlation_id),
        )

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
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

    def _health_payload() -> dict[str, object]:
        db_provider_available = importlib.util.find_spec("app.core.database") is not None
        tx_enabled: bool | None = None
        db_status = "provider_available" if db_provider_available else "not_configured"
        if db_provider_available:
            try:
                from app.core.database import get_db, transactions_enabled

                get_db().client.admin.command("ping")
                db_status = "connected"
                tx_enabled = transactions_enabled()
            except Exception:
                db_status = "unreachable"
                tx_enabled = False
        return {
            "status": "ok",
            "database": db_status,
            "transactions_enabled": tx_enabled,
        }

    @app.get("/health", tags=["Health"])
    def health_root() -> dict[str, object]:
        return _health_payload()

    @app.get(f"{API_V1_PREFIX}/health", tags=["Health"])
    def health_v1() -> dict[str, object]:
        return _health_payload()

    # Register shelters_router BEFORE identity_router so static /shelters/status and
    # /shelters/priority match before Member 1's dynamic /shelters/{shelter_id} route.
    app.include_router(shelters_router, prefix=API_V1_PREFIX)
    app.include_router(identity_router, prefix=API_V1_PREFIX)
    app.include_router(inventory_router, prefix=API_V1_PREFIX)
    app.include_router(custody_ledger_router, prefix=API_V1_PREFIX)
    return app


app = create_app()
