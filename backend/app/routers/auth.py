from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, DbSession, credentials_error
from app.core.config import settings
from app.core.security import create_access_token
from app.schemas.user import (
    PasswordChange,
    PasswordChanged,
    ProfileUpdate,
    TokenRead,
    UserCreate,
    UserRead,
)
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=201)
def register(payload: UserCreate, db: DbSession):
    return AuthService(db).register(payload)


@router.post("/login", response_model=TokenRead)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    user = AuthService(db).authenticate(form.username, form.password)
    if user is None:
        raise credentials_error()
    return TokenRead(access_token=create_access_token(user.id, user.token_version),
                     expires_in=settings.jwt_expire_minutes * 60)


@router.get("/me", response_model=UserRead)
def me(current_user: CurrentUser):
    return current_user


@router.patch("/me", response_model=UserRead)
def update_profile(payload: ProfileUpdate, current_user: CurrentUser, db: DbSession):
    return AuthService(db).update_profile(payload, current_user=current_user)


@router.post("/me/password", response_model=PasswordChanged)
def change_password(payload: PasswordChange, current_user: CurrentUser, db: DbSession):
    AuthService(db).change_password(payload, current_user=current_user)
    return PasswordChanged(message="Password changed. Please sign in again.")
