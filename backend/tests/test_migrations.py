"""Run Alembic itself on disposable databases, including the original demo user."""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

BASE = "41ec7fbba9d2"
NAMES = "7d48cb62a3fe"


@pytest.fixture
def migrations(migration_engine):
    config = Config("alembic.ini")
    config.attributes["engine"] = migration_engine
    command.upgrade(config, BASE)
    return config


def test_ac_01_3_migration_resolves_and_records_collisions(migration_engine, migrations):
    original = [" alice ", "Alice", "ALICE", "Alice-2", "ß" * 80, "ß" * 80, "Straße", "STRASSE"]
    with migration_engine.begin() as db:
        for i, value in enumerate(original):
            # An older, higher ID wins. Null timestamps sort last and ties use ID.
            db.execute(text("""
                INSERT INTO users (display_name, email, password_hash, created_at)
                VALUES (:name, :email, 'x', :date)
            """), {"name": value, "email": f"{i}@example.org",
                   "date": None if i == 0 else "2025-06-01"})
    command.upgrade(migrations, NAMES)
    with migration_engine.connect() as db:
        records = db.execute(text("SELECT id, display_name, display_name_key FROM users ORDER BY id")).all()
        assert [r.display_name for r in records[1:]] == [
            "alice-4", "Alice", "ALICE-3", "Alice-2", "ß" * 80, "ß" * 78 + "-2", "Straße", "STRASSE-2",
        ]
        assert all(r.display_name_key == r.display_name.casefold() for r in records)
        changes = db.execute(text("""
            SELECT legacy_id, original_name, assigned_name, reason
            FROM account_migration.name_changes ORDER BY legacy_id
        """)).all()
        assert changes == [
            (r.id, old, r.display_name, "duplicate")
            for old, r in zip(original, records[1:]) if old != r.display_name
        ]
    command.downgrade(migrations, BASE)
    with migration_engine.connect() as db:
        assert db.scalars(text("SELECT display_name FROM users ORDER BY id OFFSET 1")).all() == original


def test_migration_aborts_without_partial_changes_on_blank_name(migration_engine, migrations):
    with migration_engine.begin() as db:
        db.execute(text("INSERT INTO users(email, display_name, password_hash) VALUES ('blank@example.org','  ','x')"))
    with pytest.raises(ValueError, match="Blank historical display names"):
        command.upgrade(migrations, NAMES)
    with migration_engine.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == BASE
        assert db.scalar(text("SELECT count(*) FROM users")) == 2


def test_ac_01_2_migration_preserves_ownership_and_reviews(migration_engine, migrations):
    from sqlalchemy import inspect
    from sqlalchemy.orm import Session

    from app.models import User
    from app.services.item import ItemService
    from app.services.reservation import ReservationService

    with migration_engine.begin() as db:
        db.execute(text("""
            INSERT INTO users (email, display_name, password_hash) VALUES
                ('a@example.org', 'Student', 'x'), ('b@example.org', 'student', 'x'),
                ('c@example.org', 'STUDENT', 'x')
        """))
        db.execute(text("INSERT INTO items(owner_id, titre, tarif_jour) VALUES (2, 'Camera', 5)"))
        db.execute(text("""
            INSERT INTO reservations(item_id, borrower_id, date_debut, date_fin, statut)
            VALUES (1, 3, '2026-05-01', '2026-05-05', 'terminee')
        """))
        db.execute(text("INSERT INTO avis(reservation_id, note) VALUES (1, 5)"))

    command.upgrade(migrations, "head")
    with migration_engine.connect() as db:
        ids = dict(db.execute(text("SELECT email, id FROM users")).all())
        assert len(ids) == len(set(ids.values())) == 4
        assert all(value.version == 7 for value in ids.values())
        assert db.scalar(text("SELECT count(*) FROM users WHERE token_version = 0")) == 4
        assert db.scalar(text("SELECT user_id FROM account_migration.name_changes WHERE legacy_id = 3")) == ids["b@example.org"]
        inspector = inspect(db)
        for table, field, policy in [("items", "owner_id", "CASCADE"), ("reservations", "borrower_id", "NO ACTION")]:
            fk = next(k for k in inspector.get_foreign_keys(table) if k["constrained_columns"] == [field])
            assert fk["referred_table"] == "users" and fk["referred_columns"] == ["id"]
            assert fk["options"].get("ondelete", "NO ACTION") == policy
            assert [field] in [idx["column_names"] for idx in inspector.get_indexes(table)]

    with Session(migration_engine) as session, session.begin():
        owner = ids["a@example.org"]
        borrower = ids["b@example.org"]
        assert ItemService(session).owned_item(1, owner).owner_id == owner
        assert ItemService(session).detail(1)[1:] == (5, 1)
        assert ReservationService(session).get(1, current_user_id=owner).borrower_id == borrower
        assert ReservationService(session).get(1, current_user_id=borrower).item.owner_id == owner
        user = session.get(User, borrower)
        user.display_name = "Changed"
        session.flush()
        user.display_name = "student-2"
        user.password_hash = "updated"
        new = User(email="new@example.org", display_name="New", password_hash="x")
        session.add(new)
        session.flush()
        ids[new.email] = new.id
        session.execute(text("""
            INSERT INTO reservations(item_id, borrower_id, date_debut, date_fin, statut)
            VALUES (1, :id, '2026-06-01', '2026-06-05', 'active')
        """), {"id": new.id})

    command.downgrade(migrations, BASE)
    with migration_engine.begin() as db:
        assert db.execute(text("SELECT id, display_name, password_hash FROM users WHERE id = 3")).one() == (
            3, "student-2", "updated",
        )
        assert db.scalar(text("SELECT display_name FROM users WHERE id = 4")) == "STUDENT"
        assert db.scalar(text("SELECT owner_id FROM items")) == 2
        assert db.scalars(text("SELECT borrower_id FROM reservations ORDER BY id")).all() == [3, 5]
        assert db.scalar(text("""
            INSERT INTO users(email, display_name, password_hash)
            VALUES ('later@example.org', 'Later', 'x') RETURNING id
        """)) == 6

    command.upgrade(migrations, "head")
    with migration_engine.connect() as db:
        restored = dict(db.execute(text("SELECT email, id FROM users")).all())
        assert ids.items() <= restored.items()
        assert restored["later@example.org"].version == 7
        assert db.scalar(text("SELECT borrower_id FROM reservations WHERE id = 2")) == ids["new@example.org"]
        assert db.scalar(text("SELECT note FROM avis WHERE reservation_id = 1")) == 5


def test_fresh_install_and_rollback_identity_guard(migration_engine):
    config = Config("alembic.ini")
    config.attributes["engine"] = migration_engine
    command.upgrade(config, "head")
    with migration_engine.connect() as db:
        assert db.scalar(text("SELECT id FROM users")).version == 7
    command.downgrade(config, BASE)
    with migration_engine.begin() as db:
        db.execute(text("UPDATE users SET email = 'someone-else@example.org'"))
    with pytest.raises(RuntimeError, match="account mismatch"):
        command.upgrade(config, "head")
