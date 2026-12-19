from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.exceptions import DisplayNameTaken
from app.models import User
from app.schemas.user import UserCreate
from app.services.auth import AuthService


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
