"""Resolve existing display name collisions before enforcing uniqueness."""

import sqlalchemy as sa
from alembic import op

revision = "7d48cb62a3fe"
down_revision = "41ec7fbba9d2"
branch_labels = None
depends_on = None


def _assign_names(users):
    # Keep the migration independent of future changes to registration rules.
    invalid = [row.id for row in users if not row.display_name.strip()]
    if invalid:
        raise ValueError(f"Blank historical display names for user IDs {invalid}. Correct before upgrading.")

    reserved = {row.display_name.strip().casefold() for row in users}
    seen = set()
    next_suffix = {}
    for row in users:
        name = row.display_name.strip()
        key = name.casefold()
        reason = "trim"
        if key in seen:
            reason = "duplicate"
            number = next_suffix.get(key, 2)
            while True:
                suffix = f"-{number}"
                candidate = name[:80 - len(suffix)] + suffix
                number += 1
                if candidate.casefold() not in reserved:
                    break
            next_suffix[key] = number
            name = candidate
            reserved.add(name.casefold())
        seen.add(key)
        yield {"id": row.id, "old": row.display_name, "name": name, "key": name.casefold(), "reason": reason}


def upgrade():
    db = op.get_bind()
    op.execute("LOCK TABLE users IN ACCESS EXCLUSIVE MODE")
    users = db.execute(sa.text(
        "SELECT id, display_name FROM users ORDER BY created_at NULLS LAST, id"
    )).all()
    values = list(_assign_names(users))

    # Keep private migration records outside the application's public schema.
    op.execute("CREATE SCHEMA IF NOT EXISTS account_migration")
    op.create_table(
        "name_changes",
        sa.Column("legacy_id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("original_name", sa.String(80), nullable=False),
        sa.Column("assigned_name", sa.String(80), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("manually_changed", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="account_migration",
    )
    op.add_column("users", sa.Column("display_name_key", sa.Text()))
    if values:
        db.execute(sa.text("""
            UPDATE users SET display_name = :name, display_name_key = :key WHERE id = :id
        """), values)
    changes = [entry for entry in values if entry["old"] != entry["name"]]
    if changes:
        db.execute(sa.text("""
            INSERT INTO account_migration.name_changes (legacy_id, original_name, assigned_name, reason)
            VALUES (:id, :old, :name, :reason)
        """), changes)
    op.alter_column("users", "display_name_key", nullable=False)
    op.create_unique_constraint("uq_users_display_name_key", "users", ["display_name_key"])


def downgrade():
    op.drop_constraint("uq_users_display_name_key", "users", type_="unique")
    op.execute("""
        UPDATE users u SET display_name = c.original_name
        FROM account_migration.name_changes c
        WHERE u.id = c.legacy_id AND NOT c.manually_changed AND u.display_name = c.assigned_name
    """)
    op.drop_column("users", "display_name_key")
    op.drop_table("name_changes", schema="account_migration")
    # The next revision retains an identity snapshot across a full rollback.
    if not op.get_bind().scalar(sa.text("SELECT to_regclass('account_migration.user_id_map')")):
        op.execute("DROP SCHEMA account_migration")
