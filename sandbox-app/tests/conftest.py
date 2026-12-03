import pytest
from fastapi.testclient import TestClient

from app.db import build_connection, reset_conn
from app.main import app

A = {"x-api-key": "demo-key-a"}
B = {"x-api-key": "demo-key-b"}


@pytest.fixture(autouse=True)
def fresh_db():
    reset_conn(build_connection())
    yield
    reset_conn(None)


@pytest.fixture
def client():
    return TestClient(app)
