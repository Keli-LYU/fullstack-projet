"""Switch user identity and all ownership references to UUIDv7."""

import sqlalchemy as sa
from alembic import op
from uuid6 import uuid7

revision = "d3acdf6f792a"
down_revision = "7d48cb62a3fe"
branch_labels = None
depends_on = None

REFERENCES = (
    ("items", "owner_id", "CASCADE"),
    ("reservations", "borrower_id", "NO ACTION"),
)


def _replace_keys(*, to_uuid):
    """Backfill and verify all references before removing old keys (under table locks)."""
    db = op.get_bind()
    old, new = ("legacy_id", "user_id") if to_uuid else ("user_id", "legacy_id")
    target = sa.Uuid() if to_uuid else sa.Integer()
    op.add_column("users", sa.Column("new_id", target))
    op.execute(f"""
        UPDATE users u SET new_id = m.{new}
        FROM account_migration.user_id_map m WHERE u.id = m.{old} AND u.email = m.email
    """)
    op.alter_column("users", "new_id", nullable=False)
    for table, field, _ in REFERENCES:
        op.add_column(table, sa.Column("new_id", target))
        op.execute(f"UPDATE {table} t SET new_id = u.new_id FROM users u WHERE t.{field} = u.id")
        op.alter_column(table, "new_id", nullable=False)
        if db.scalar(sa.text(f"""
            SELECT EXISTS (SELECT FROM {table} t JOIN users u ON t.{field} = u.id
                           WHERE t.new_id IS DISTINCT FROM u.new_id)
        """)):
            raise RuntimeError(f"Ownership check failed for {table}")
    for table, field, _ in REFERENCES:
        # PostgreSQL drops the owned index and outgoing FK with the old column.
        op.drop_column(table, field)
        op.alter_column(table, "new_id", new_column_name=field)
    op.drop_column("users", "id")
    op.alter_column("users", "new_id", new_column_name="id")
    op.create_primary_key("users_pkey", "users", ["id"])
    for table, field, ondelete in REFERENCES:
        op.create_index(f"ix_{table}_{field}", table, [field])
        op.create_foreign_key(f"{table}_{field}_fkey", table, "users", [field], ["id"], ondelete=ondelete)


def upgrade():
    db = op.get_bind()
    op.execute("LOCK TABLE users, items, reservations IN ACCESS EXCLUSIVE MODE")
    # Keep the private map over downgrade/re-upgrade. Never bind a recycled
    # legacy ID to a different account. The application cannot change email.
    op.execute("""
        CREATE TABLE IF NOT EXISTS account_migration.user_id_map (
            legacy_id integer PRIMARY KEY,
            user_id uuid UNIQUE NOT NULL,
            email varchar(255) NOT NULL
        )
    """)
    if db.scalar(sa.text("""
        SELECT EXISTS (
            SELECT FROM users u JOIN account_migration.user_id_map m ON u.id = m.legacy_id
            WHERE m.email <> u.email OR NOT (m.user_id::text ~ '^........-....-7...-[89ab]')
        )
    """)):
        raise RuntimeError("Invalid UUID or account mismatch in the legacy user ID map")
    missing = db.execute(sa.text("""
        SELECT id, email FROM users u
        WHERE NOT EXISTS (SELECT FROM account_migration.user_id_map m WHERE m.legacy_id = u.id)
        ORDER BY id
    """)).all()
    if missing:
        db.execute(sa.text("""
            INSERT INTO account_migration.user_id_map(legacy_id, user_id, email)
            VALUES (:id, :uuid, :email)
        """), [{"id": row.id, "uuid": uuid7(), "email": row.email} for row in missing])
    _replace_keys(to_uuid=True)
    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("name_changes", sa.Column("user_id", sa.Uuid()), schema="account_migration")
    op.execute("""
        UPDATE account_migration.name_changes c SET user_id = m.user_id
        FROM account_migration.user_id_map m WHERE m.legacy_id = c.legacy_id
    """)
    op.alter_column("name_changes", "user_id", nullable=False, schema="account_migration")
    op.create_unique_constraint("uq_name_changes_user", "name_changes", ["user_id"], schema="account_migration")
    # Rollback must respect later edits, even an edit back to the assigned name.
    op.execute("""
        CREATE FUNCTION account_migration.mark_renamed() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE account_migration.name_changes SET manually_changed = true
            WHERE user_id = NEW.id AND NOT manually_changed;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER mark_renamed AFTER UPDATE OF display_name ON users
        FOR EACH ROW WHEN (OLD.display_name IS DISTINCT FROM NEW.display_name)
        EXECUTE FUNCTION account_migration.mark_renamed()
    """)


def downgrade():
    op.execute("LOCK TABLE users, items, reservations IN ACCESS EXCLUSIVE MODE")
    op.execute("DROP TRIGGER mark_renamed ON users")
    op.execute("DROP FUNCTION account_migration.mark_renamed()")
    op.drop_column("name_changes", "user_id", schema="account_migration")
    # New users only need an integer ID on rollback. Reserve all previously
    # mapped IDs, including those of users who may have since been removed.
    op.execute("""
        INSERT INTO account_migration.user_id_map(legacy_id, user_id, email)
        SELECT (SELECT coalesce(max(legacy_id), 0) FROM account_migration.user_id_map)
               + row_number() OVER (ORDER BY u.id), u.id, u.email
        FROM users u
        WHERE NOT EXISTS (SELECT FROM account_migration.user_id_map m WHERE u.id = m.user_id)
    """)
    _replace_keys(to_uuid=False)
    op.execute("CREATE SEQUENCE users_id_seq AS integer OWNED BY users.id")
    op.execute("""
        SELECT setval('users_id_seq', GREATEST(coalesce(max(legacy_id), 0) + 1, 1), false)
        FROM account_migration.user_id_map
    """)
    op.execute("ALTER TABLE users ALTER COLUMN id SET DEFAULT nextval('users_id_seq')")
    op.drop_column("users", "token_version")
