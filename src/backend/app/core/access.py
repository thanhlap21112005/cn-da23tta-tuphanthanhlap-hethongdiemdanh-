"""Role checks for routes that modify academic data."""

from fastapi import Depends

from .security import require_admin_or_lecturer


def require_authenticated_write_access(_: object = Depends(require_admin_or_lecturer)) -> None:
    """Require an authenticated Admin or Giảng viên for mutations."""
