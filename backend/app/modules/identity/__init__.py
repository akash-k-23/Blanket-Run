from app.modules.identity.dependencies import (
    get_current_user,
    get_database,
    get_identity_service,
    require_role,
    require_verified_donor,
    require_verified_shelter,
)
from app.modules.identity.repository import IdentityRepository, ensure_indexes
from app.modules.identity.router import router
from app.modules.identity.service import IdentityService

__all__ = [
    "IdentityRepository",
    "IdentityService",
    "ensure_indexes",
    "get_current_user",
    "get_database",
    "get_identity_service",
    "require_role",
    "require_verified_donor",
    "require_verified_shelter",
    "router",
]
