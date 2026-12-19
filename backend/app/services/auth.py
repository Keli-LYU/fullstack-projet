from sqlalchemy.exc import IntegrityError

from app.core.exceptions import DisplayNameTaken, EmailAlreadyUsed
from app.core.security import hash_password, verify_password
from app.models import User
from app.repositories.user import UserRepository

# Unknown users still pay the normal password-verification cost.
DUMMY_HASH = hash_password("not-a-user-password")


def _raise_account_conflict(exc: IntegrityError):
    if getattr(exc.orig, "sqlstate", None) == "23505":
        constraint = exc.orig.diag.constraint_name
        if constraint == "users_email_key":
            raise EmailAlreadyUsed("This email address is already registered.") from exc
        if constraint == "uq_users_display_name_key":
            raise DisplayNameTaken("This display name is already taken.") from exc
    raise exc


class AuthService:
    def __init__(self, db):
        self.db = db
        self.users = UserRepository(db)

    def register(self, payload):
        if self.users.get_by_email(str(payload.email)) is not None:
            raise EmailAlreadyUsed("This email address is already registered.")
        user = User(email=str(payload.email), display_name=payload.display_name,
                    password_hash=hash_password(payload.password.get_secret_value()))
        try:
            with self.db.begin_nested():
                return self.users.add(user)
        except IntegrityError as exc:
            _raise_account_conflict(exc)

    def authenticate(self, email, password):
        user = self.users.get_by_email(email)
        valid = verify_password(password, user.password_hash if user else DUMMY_HASH)
        return user if user is not None and valid else None
