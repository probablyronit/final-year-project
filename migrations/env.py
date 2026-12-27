from alembic import context
from cine.db import engine, db_url
from cine.schema_v1 import metadata

with engine(db_url()).connect() as connection:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
