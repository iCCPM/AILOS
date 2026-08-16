"""Identity context: Account is infrastructure, never a mastery source (C-USER-VS-TWIN)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4


@dataclass(frozen=True, slots=True)
class Account:
    """Login / auth identity. Must not carry learning or mastery fields."""

    account_id: UUID

    @staticmethod
    def create(*, account_id: UUID | None = None) -> Account:
        return Account(account_id=account_id or uuid4())
