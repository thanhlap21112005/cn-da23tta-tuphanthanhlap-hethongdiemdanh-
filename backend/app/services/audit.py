"""Record sensitive operations in the same transaction as the change itself."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.orm import Session

from ..models import AuditLogModel, UserModel


def record(db: Session, user: UserModel, action: str, entity: str, entity_id: str | None = None, detail: str | None = None) -> None:
    """Stage an audit row; it is committed (or rolled back) together with the caller's change."""
    db.add(AuditLogModel(
        id=str(uuid4()), user_id=user.id, username=user.username, action=action, entity=entity,
        entity_id=entity_id, detail=(detail or None) and detail[:1000],
    ))
