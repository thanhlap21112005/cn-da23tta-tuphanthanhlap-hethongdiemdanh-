from __future__ import annotations
import os
from collections.abc import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from .core.environment import load_local_environment

# Load backend/.env before reading DATABASE_URL.  This keeps command-line
# environment variables authoritative while allowing local SQL Server setup.
load_local_environment()
DEFAULT_DATABASE_URL = "sqlite:///./backend/data/faceattendance.db"
database_url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)

class Base(DeclarativeBase): pass

def _engine(url: str):
    engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _): connection.execute("PRAGMA foreign_keys=ON")
    return engine

engine = _engine(database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def configure_database(url: str) -> None:
    global engine, SessionLocal, database_url
    engine.dispose(); database_url = url; engine = _engine(url); SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try: yield db
    finally: db.close()
