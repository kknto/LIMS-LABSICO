import os
import sys
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./data/test_lims.db"
os.environ["LIMS_DEV_AUTH_HEADERS"] = "1"
os.environ["LIMS_SEED_DEMO"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app
from app.services import seed_catalogs
from app.database import SessionLocal


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_catalogs(db)
    with TestClient(app) as test_client:
        yield test_client
