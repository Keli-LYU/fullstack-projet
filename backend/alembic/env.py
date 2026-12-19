import logging

from alembic import context
from app.core.config import settings
from app.db.session import engine
from app.models import Base

logging.basicConfig(level=logging.INFO)
target_metadata = Base.metadata

if context.is_offline_mode():
    context.configure(url=settings.database_url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with context.config.attributes.get("engine", engine).connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
