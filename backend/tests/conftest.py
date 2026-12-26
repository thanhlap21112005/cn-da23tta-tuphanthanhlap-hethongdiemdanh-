import os

# Tests use fake face services; never load or download InsightFace at startup.
os.environ.setdefault("FACE_PRELOAD_MODEL", "0")

from backend.app.core.environment import load_local_environment

# Use the local key when configured; otherwise a throwaway key for this run.
load_local_environment()
if not os.getenv("FACE_IMAGE_ENCRYPTION_KEY"):
    from backend.app.services.face_image_crypto import generate_key

    os.environ["FACE_IMAGE_ENCRYPTION_KEY"] = generate_key()

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.app import database
from backend.app.database import configure_database
from backend.app.core.security import create_access_token, hash_password
from backend.app.main import app
from backend.app.models import UserModel
from backend.app.seed import seed


@pytest.fixture
def client(tmp_path: Path):
    database_url = f"sqlite:///{(tmp_path / 'phase9-test.db').as_posix()}"
    config = Config("backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    configure_database(database_url)
    seed()
    db = database.SessionLocal()
    try:
        admin = UserModel(id="test-admin", username="testadmin", password_hash=hash_password("test-password-123"), role="Admin", status="Đang hoạt động")
        db.add(admin)
        db.commit()
        token, _ = create_access_token(admin)
    finally:
        db.close()
    with TestClient(app) as test_client:
        test_client.headers.update({"Authorization": f"Bearer {token}"})
        yield test_client
