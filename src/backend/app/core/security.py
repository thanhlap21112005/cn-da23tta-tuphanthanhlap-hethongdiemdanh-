"""Password verification and signed bearer tokens for the local FastAPI API."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .environment import load_local_environment
from ..database import get_db
from ..models import UserModel

load_local_environment()

_bearer = HTTPBearer(auto_error=False)
_token_secret = os.getenv("AUTH_TOKEN_SECRET", "") or secrets.token_urlsafe(48)
_token_ttl_seconds = int(os.getenv("AUTH_TOKEN_TTL_SECONDS", "28800"))


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600_000)
    return "pbkdf2_sha256$600000$%s$%s" % (base64.urlsafe_b64encode(salt).decode("ascii"), base64.urlsafe_b64encode(digest).decode("ascii"))


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, encoded_salt, encoded_digest = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), base64.urlsafe_b64decode(encoded_salt), int(iterations))
        return hmac.compare_digest(digest, base64.urlsafe_b64decode(encoded_digest))
    except (ValueError, TypeError):
        return False


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def create_access_token(user: UserModel) -> tuple[str, int]:
    expires_at = int(time.time()) + _token_ttl_seconds
    payload = json.dumps({"sub": user.id, "exp": expires_at, "nonce": secrets.token_urlsafe(12)}, separators=(",", ":")).encode("utf-8")
    encoded_payload = _encode(payload)
    signature = hmac.new(_token_secret.encode("utf-8"), encoded_payload.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded_payload}.{_encode(signature)}", expires_at


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)) -> UserModel:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Cần đăng nhập để sử dụng API.", headers={"WWW-Authenticate": "Bearer"})
    try:
        encoded_payload, encoded_signature = credentials.credentials.split(".", 1)
        expected = hmac.new(_token_secret.encode("utf-8"), encoded_payload.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _decode(encoded_signature)):
            raise ValueError
        payload = json.loads(_decode(encoded_payload))
        if not isinstance(payload.get("sub"), str) or int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError
    except (ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.", headers={"WWW-Authenticate": "Bearer"})
    user = db.get(UserModel, payload["sub"])
    if not user or user.status != "Đang hoạt động":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Tài khoản không còn hoạt động.", headers={"WWW-Authenticate": "Bearer"})
    return user


def require_admin_or_lecturer(current_user: UserModel = Depends(get_current_user)) -> UserModel:
    if current_user.role not in {"Admin", "Giảng viên"}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tài khoản không có quyền thực hiện thao tác này.")
    return current_user


def require_admin(current_user: UserModel = Depends(get_current_user)) -> UserModel:
    if current_user.role != "Admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ Admin mới được thực hiện thao tác này.")
    return current_user
