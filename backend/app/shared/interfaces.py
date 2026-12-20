"""Cross-module port interfaces expected by Member 3 (`shelters`)."""

from __future__ import annotations

from typing import Any, Protocol


class ShelterVerificationPort(Protocol):
    def is_shelter_verified(self, shelter_id: str) -> bool: ...

    def get_shelter_location(self, shelter_id: str) -> dict[str, Any] | None: ...
