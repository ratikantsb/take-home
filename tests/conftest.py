import pytest
from fastapi.testclient import TestClient

from main import create_app


@pytest.fixture
def database_url(tmp_path):
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def app(database_url):
    return create_app(database_url)


@pytest.fixture
def client(app):
    with TestClient(app, raise_server_exceptions=False) as http:
        yield http


@pytest.fixture
def funded(client):
    def post(path, key, **body):
        return client.post(path, headers={"Idempotency-Key": key}, json=body)

    for key in ("a", "b"):
        assert post("/accounts", key).status_code == 201
    assert post("/accounts/1/deposits", "fund", amount_paise=100).status_code == 200
    return post
