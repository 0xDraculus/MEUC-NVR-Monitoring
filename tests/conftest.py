import os
import pathlib
import shutil
import tempfile

import pytest
from fastapi.testclient import TestClient

temp = pathlib.Path(tempfile.mkdtemp(prefix="meuc-tests-"))
os.environ["MEUC_HOME"] = str(temp)
os.environ["MEUC_SIMULATOR"] = "1"
os.environ["MEUC_HOST"] = "127.0.0.1"
from app import jobs
from app.config import Options
from app.db import Base, Session, Setting, engine, migrate
from app.main import app
from app.security import attempts


@pytest.fixture(autouse=True)
def clean():
    migrate()
    with Session.begin() as db:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name not in ("roles", "application_settings"):
                db.execute(table.delete())
        db.get(Setting, 1).data = Options(
            ranges="10.0.0.0/24", daily=False, backup=False
        ).model_dump()
    attempts.clear()
    jobs.active = None


@pytest.fixture
def client():
    with TestClient(
        app, base_url="http://127.0.0.1:8000", headers={"X-MEUC": "1"}
    ) as c:
        yield c


@pytest.fixture
def admin(client):
    assert (
        client.post(
            "/api/auth/setup", json=dict(name="operator", password="testOnly-48291")
        ).status_code
        == 200
    )
    client.headers["X-CSRF"] = client.get("/api/state").json()["csrf"]
    return client


def pytest_sessionfinish(session, exitstatus):
    engine.dispose()
    shutil.rmtree(temp, ignore_errors=True)
