from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from app.core.exceptions import DisplayNameTaken
from app.models import User
from app.schemas.user import UserCreate
from app.services.auth import AuthService
from sqlalchemy import delete, select
from sqlalchemy.orm import Session


def test_concurrent_registration_one_name(engine):
    name = f"Student-{uuid4()}"
    emails = [f"{uuid4()}@example.org" for _ in range(2)]
    start = Barrier(2, timeout=10)

    def register(index):
        payload = UserCreate(email=emails[index], display_name=name if index else name.upper(),
                             password="registration-password")
        try:
            with Session(engine) as session, session.begin():
                session.connection()
                start.wait()
                AuthService(session).register(payload)
                return True
        except DisplayNameTaken:
            return False

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(register, [0, 1]))
        assert sum(results) == 1
        with Session(engine) as db:
            assert db.scalars(select(User.email).where(User.display_name_key == name.casefold())).all() == [
                emails[results.index(True)]
            ]
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(User).where(User.email.in_(emails)))


def test_ac_02_4_concurrent_rename_and_registration(engine):
    from app.schemas.user import ProfileUpdate

    name = f"Student-{uuid4()}"
    original = f"Original-{uuid4()}"
    emails = [f"{uuid4()}@example.org" for _ in range(2)]
    with Session(engine) as db, db.begin():
        existing = User(email=emails[0], display_name=original, password_hash="x")
        db.add(existing)
        db.flush()
        user_id = existing.id
    start = Barrier(2, timeout=10)

    def claim(register):
        try:
            with Session(engine) as db, db.begin():
                svc = AuthService(db)
                user = db.get(User, user_id)
                start.wait()
                if register:
                    svc.register(UserCreate(email=emails[1], display_name=name.upper(),
                                            password="registration-password"))
                else:
                    svc.update_profile(ProfileUpdate(display_name=name), current_user=user)
                return True
        except DisplayNameTaken:
            return False

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            renamed, registered = pool.map(claim, [False, True])
        assert renamed != registered
        with Session(engine) as db:
            assert db.get(User, user_id).display_name == (name if renamed else original)
            assert db.scalars(select(User.email).where(User.display_name_key == name.casefold())).all() == [
                emails[int(registered)]
            ]
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(User).where(User.email.in_(emails)))


def test_ac_03_1_concurrent_password_changes_accept_the_old_password_once(engine):
    from app.core.exceptions import InvalidSession
    from app.core.security import hash_password, verify_password
    from app.schemas.user import PasswordChange

    old = "previous-password"
    with Session(engine) as db, db.begin():
        user = User(email=f"{uuid4()}@example.org", display_name=str(uuid4()), password_hash=hash_password(old))
        db.add(user)
        db.flush()
        user_id = user.id
    start = Barrier(2, timeout=10)

    def change(password):
        with Session(engine) as db, db.begin():
            account = db.get(User, user_id)
            start.wait()
            try:
                AuthService(db).change_password(
                    PasswordChange(current_password=old, new_password=password), current_user=account,
                )
                return password
            except InvalidSession:
                return None

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(change, ["first-new-password", "second-new-password"]))
        assert results.count(None) == 1
        with Session(engine) as db:
            user = db.get(User, user_id)
            assert user.token_version == 1
            assert verify_password(next(value for value in results if value), user.password_hash)
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(User).where(User.id == user_id))
