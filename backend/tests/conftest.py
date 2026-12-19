from contextlib import contextmanager
from uuid import uuid4

import psycopg
from psycopg import sql
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings
from app.core.security import create_access_token
from app.main import app
from app.models import Base, User


@contextmanager
def temporary_database():
    normal = make_url(settings.database_url)
    url = make_url(settings.test_database_url) if settings.test_database_url else normal.set(database=normal.database + "_test")
    if not url.database.endswith("_test") or url.database == normal.database:
        raise RuntimeError("Tests require a separate *_test database")
    # Never reuse a test schema from before an incompatible migration.
    url = url.set(database=f"gearshare_{uuid4().hex}_test")
    admin_url = url.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False)
    name = sql.Identifier(url.database)
    with psycopg.connect(admin_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(name))
        engine = create_engine(url)
        try:
            yield engine
        finally:
            engine.dispose()
            admin.execute(sql.SQL("DROP DATABASE {}").format(name))


@pytest.fixture(scope="session")
def engine():
    with temporary_database() as db_engine:
        Base.metadata.create_all(db_engine)
        yield db_engine


@pytest.fixture
def migration_engine():
    with temporary_database() as db_engine:
        yield db_engine


@pytest.fixture
def db(engine):
    with engine.connect() as connection:
        transaction = connection.begin()
        connection.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
        with Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(db):
    def override():
        yield db
    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def user(db, name):
    result = User(email=f"{name.lower()}@esiee.fr", display_name=name, password_hash="x")
    db.add(result)
    db.flush()
    return result


@pytest.fixture
def alice(db):
    return user(db, "Alice")


@pytest.fixture
def bob(db, alice):
    return user(db, "Bob")


@pytest.fixture
def charlie(db, bob):
    return user(db, "Charlie")


def authenticated_client(user):
    return TestClient(app, headers={"Authorization": f"Bearer {create_access_token(user.id, user.token_version)}"})


@pytest.fixture
def client_alice(client, alice):
    with authenticated_client(alice) as result:
        yield result


@pytest.fixture
def client_bob(client, bob):
    with authenticated_client(bob) as result:
        yield result


@pytest.fixture
def client_charlie(client, charlie):
    with authenticated_client(charlie) as result:
        yield result


@pytest.fixture
def item_velo(client_alice):
    response = client_alice.post("/items", json={
        "titre": "Vélo de ville", "description": "Trois vitesses", "tarif_jour": 8.5,
    })
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def reservation_active(client_bob, item_velo):
    response = client_bob.post("/reservations", json={
        "item_id": item_velo["id"], "date_debut": "2026-09-01", "date_fin": "2026-09-05",
    })
    assert response.status_code == 201, response.text
    return response.json()
