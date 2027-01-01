"""Alembic environment. The URL comes from application settings."""

import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from pharmasignal.core.config import load_settings
from pharmasignal.data.database import create_engine
from pharmasignal.data.orm import Base


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    url = load_settings().database_url
    if url is None:
        raise RuntimeError("DATABASE_URL is not set")
    engine = create_engine(url.get_secret_value())
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


asyncio.run(main())
