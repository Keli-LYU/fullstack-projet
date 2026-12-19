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
