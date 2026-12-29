from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.security import create_access_token, get_current_user, verify_password
from ...database import get_db
from ...models import UserModel
from ...schemas.models import AuthUser, LoginRequest, LoginResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


def as_user(user: UserModel) -> AuthUser:
    return AuthUser(id=user.id, username=user.username, role=user.role)


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(UserModel).where(UserModel.username == payload.username))
    if not user or not verify_password(payload.password, user.password_hash) or user.status != "Đang hoạt động":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Tên đăng nhập hoặc mật khẩu không đúng.")
    token, expires_at = create_access_token(user)
    return LoginResponse(access_token=token, expires_at=expires_at, user=as_user(user))


@router.get("/me", response_model=AuthUser)
def me(current_user: UserModel = Depends(get_current_user)):
    return as_user(current_user)
