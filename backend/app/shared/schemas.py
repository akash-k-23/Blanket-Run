"""Shared response and user schemas expected by Member 3 (`shelters`)."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel

from app.shared.enums import UserRole

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    message: str
    data: T


class CurrentUser(BaseModel):
    user_id: str
    email: str
    role: UserRole
    is_verified: bool = False
