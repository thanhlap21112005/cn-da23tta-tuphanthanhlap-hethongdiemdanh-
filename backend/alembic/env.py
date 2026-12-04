import os
from alembic import context
from alembic.config import Config
from sqlalchemy import engine_from_config,pool
from backend.app.database import Base
import backend.app.models
config=context.config
# A URL passed through Alembic's Config (as the test suite does) must win over
# backend/.env.  During ordinary CLI use the ini value is unchanged, so the
# local DATABASE_URL remains the operational default.
configured_url = config.get_main_option("sqlalchemy.url")
ini_url = Config(config.config_file_name).get_main_option("sqlalchemy.url")
if configured_url == ini_url:
 config.set_main_option("sqlalchemy.url",os.getenv("DATABASE_URL",configured_url))
target_metadata=Base.metadata
# Tables created by tools rather than this project (SSMS stores database
# diagrams in dbo.sysdiagrams). Autogenerate must never propose dropping them.
EXTERNAL_TABLES={"sysdiagrams"}
def include_object(obj,name,type_,reflected,compare_to):
 return not (type_=="table" and reflected and compare_to is None and name in EXTERNAL_TABLES)
def run_migrations_offline():
 context.configure(url=config.get_main_option("sqlalchemy.url"),target_metadata=target_metadata,literal_binds=True,include_object=include_object)
 with context.begin_transaction(): context.run_migrations()
def run_migrations_online():
 connectable=engine_from_config(config.get_section(config.config_ini_section),prefix="sqlalchemy.",poolclass=pool.NullPool)
 with connectable.connect() as connection:
  context.configure(connection=connection,target_metadata=target_metadata,include_object=include_object)
  with context.begin_transaction(): context.run_migrations()
if context.is_offline_mode(): run_migrations_offline()
else: run_migrations_online()
