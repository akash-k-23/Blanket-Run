"""Auth middleware bridge delegating JWT verification strictly to Member 1."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends

from app.modules.identity.dependencies import get_current_user as _m1_get_current_user
from app.modules.identity.schemas import CurrentUser as M1CurrentUser
from app.shared.enums import UserRole
from app.shared.exceptions import ForbiddenError
from app.shared.schemas import CurrentUser


def _to_shared_user(m1_user: M1CurrentUser) -> CurrentUser:
    return CurrentUser(
        user_id=m1_user.user_id,
        email=str(m1_user.email),
        role=UserRole(m1_user.role.lower()),
        is_verified=(m1_user.verification_status == "VERIFIED"),
    )


def get_current_user(
    m1_user: M1CurrentUser = Depends(_m1_get_current_user),
) -> CurrentUser:
    return _to_shared_user(m1_user)


def require_roles(*allowed_roles: UserRole | str) -> Callable[..., CurrentUser]:
    normalized = frozenset(
        r.value.lower() if isinstance(r, UserRole) else str(r).lower()
        for r in allowed_roles
    )

    def _guard(
        current_user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if current_user.role.value.lower() not in normalized:
            raise ForbiddenError("You do not have permission to access this resource.")
        return current_user

    return _guard
