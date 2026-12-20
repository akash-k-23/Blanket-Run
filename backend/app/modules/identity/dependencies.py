import inspect
from collections.abc import Callable, Generator
from typing import Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.modules.identity.constants import UserRole
from app.modules.identity.errors import (
    DatabaseUnavailableError,
    ForbiddenError,
    UnauthorizedError,
)
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.schemas import CurrentUser, DonorSummary, ShelterSummary
from app.modules.identity.service import IdentityService

bearer_scheme = HTTPBearer(auto_error=False)


def get_database() -> Generator[Any, None, None]:
    """Injectable database boundary for the Identity & Verification module.

    Member 2 owns shared MongoDB connection management at `app.core.database.get_db`.
    This dependency delegates directly to `app.core.database.get_db` (supporting
    either a plain function returning a PyMongo `Database` or a generator yielding
    one) without creating any competing `MongoClient` instance.

    In tests, override this dependency via `app.dependency_overrides[get_database]`.
    """
    try:
        from app.core.database import get_db  # type: ignore[import-not-found]
    except ImportError as exc:
        raise DatabaseUnavailableError(
            message=(
                "Shared database provider (app.core.database.get_db) is not yet "
                "implemented by Member 2."
            ),
            details={"expected_provider": "app.core.database.get_db"},
        ) from exc

    provided = get_db()
    if inspect.isgenerator(provided):
        try:
            yield next(provided)
        finally:
            try:
                next(provided)
            except StopIteration:
                pass
    else:
        yield provided


def get_identity_service(db: Any = Depends(get_database)) -> IdentityService:
    return IdentityService(IdentityRepository(db))


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    service: IdentityService = Depends(get_identity_service),
) -> CurrentUser:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise UnauthorizedError(
            message="Missing or invalid Authorization Bearer header.",
            code="UNAUTHORIZED",
        )
    return service.authenticate_token(credentials.credentials)


def require_role(*allowed_roles: str | UserRole) -> Callable[..., CurrentUser]:
    normalized = frozenset(
        role.value if isinstance(role, UserRole) else role for role in allowed_roles
    )

    def _role_guard(
        current_user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if current_user.role not in normalized:
            raise ForbiddenError(
                message="You do not have permission to access this resource.",
                code="FORBIDDEN",
                details={
                    "required_roles": sorted(normalized),
                    "actual_role": current_user.role,
                },
            )
        return current_user

    return _role_guard


def require_verified_shelter(
    current_user: CurrentUser = Depends(require_role(UserRole.SHELTER)),
    service: IdentityService = Depends(get_identity_service),
) -> ShelterSummary:
    if not current_user.profile_id:
        raise ForbiddenError(
            message="Shelter profile is required before performing this action.",
            code="SHELTER_NOT_VERIFIED",
        )
    return service.get_shelter_verified_or_raise(current_user.profile_id)


def require_verified_donor(
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: IdentityService = Depends(get_identity_service),
) -> DonorSummary:
    if not current_user.profile_id:
        raise ForbiddenError(
            message="Donor profile is required before performing this action.",
            code="DONOR_NOT_VERIFIED",
        )
    return service.get_donor_verified_or_raise(current_user.profile_id)
