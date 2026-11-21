from __future__ import annotations

import os
import sys
from unittest.mock import AsyncMock, MagicMock
from contextlib import asynccontextmanager
import pytest
from starlette.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT_ROOT = os.path.abspath(os.path.join(BACKEND_DIR, ".."))

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from main import app
from app.db.database import get_db


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "integration: mark test as integration test requiring live server"
    )


@pytest.fixture(scope="session")
def client() -> TestClient:
    """Fixture TestClient chạy in-process không cần server thật."""
    @asynccontextmanager
    async def noop_lifespan(fastapi_app):
        yield

    async def override_get_db():
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_result.scalars.return_value.first.return_value = None
        mock_result.scalar_one_or_none.return_value = None
        mock_result.fetchall.return_value = []
        mock_session.execute.return_value = mock_result
        yield mock_session

    orig_lifespan = app.router.lifespan_context
    app.router.lifespan_context = noop_lifespan
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            yield c
    finally:
        app.router.lifespan_context = orig_lifespan
        app.dependency_overrides.pop(get_db, None)

