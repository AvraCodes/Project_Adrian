"""
Alembic environment: how migrations connect to the database.

Big picture: `alembic upgrade head` (via `make migrate`) runs this file. It takes the
database address from Adrian's settings (DATABASE_URL), connects, and applies any
migration files in migrations/versions/ that have not run yet.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from adrian.config import get_settings
from adrian.db.models import Base

config = context.config

# Use the logging setup written in alembic.ini (when run from the command line).
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Table definitions Alembic compares against for autogenerate (`alembic revision
# --autogenerate`): every table declared in adrian/db/models.py.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Write migration SQL to stdout instead of running it (`alembic upgrade --sql`)."""
    context.configure(
        url=get_settings().database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect to the database and apply pending migrations in one transaction."""
    # NullPool: a migration run is a one-off, so we don't keep connections around.
    engine = create_engine(get_settings().database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
