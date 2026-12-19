from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict
from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.models import User
from app.repositories.user import UserRepository


def get_db():
    with SessionLocal() as session:
        try:
            yield session
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise Conflict('Operation conflicts with existing data.') from exc
        except Exception:
            session.rollback()
            raise

DbSession = Annotated[Session, Depends(get_db)]


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def credentials_error():
    return HTTPException(status_code=401, detail="Authentication required or invalid.",
                         headers={"WWW-Authenticate": "Bearer"})


def get_current_user(db: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]) -> User:
    if token is None:
        raise credentials_error()
    try:
        user_id, version = decode_access_token(token)
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise credentials_error() from None
    user = UserRepository(db).get(user_id)
    if user is None or user.token_version != version:
        raise credentials_error()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
