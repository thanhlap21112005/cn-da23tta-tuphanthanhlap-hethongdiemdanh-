"""Read-only access to the audit log (Admin only)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.security import require_admin
from ...database import get_db
from ...models import AuditLogModel
from ...schemas import AuditLog

router = APIRouter(prefix="/audit-logs", tags=["Audit"], dependencies=[Depends(require_admin)])


@router.get("", response_model=list[AuditLog])
def listing(entity: str | None = None, limit: int = Query(200, ge=1, le=1000), db: Session = Depends(get_db)):
    query = select(AuditLogModel).order_by(AuditLogModel.created_at.desc()).limit(limit)
    if entity:
        query = query.where(AuditLogModel.entity == entity)
    return list(db.scalars(query))
