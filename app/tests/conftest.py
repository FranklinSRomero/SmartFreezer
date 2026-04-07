from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import db_session
from app.main import app


class FakeSession:
    async def execute(self, *_args, **_kwargs):
        return None


@pytest.fixture
def fake_session() -> AsyncIterator[FakeSession]:
    return FakeSession()


@pytest.fixture
def client(fake_session: FakeSession) -> AsyncIterator[TestClient]:
    async def override_db_session():
        yield fake_session

    app.dependency_overrides[db_session] = override_db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
