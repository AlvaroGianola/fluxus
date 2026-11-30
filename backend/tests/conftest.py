"""Fixtures comunes. Los tests usan la base fluxus_test, nunca la de desarrollo."""

import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.db import get_engine

# Apuntar toda la app a la base de tests antes de crear engines.
os.environ["DATABASE_URL_OVERRIDE"] = Settings().test_database_url
get_settings.cache_clear()
get_engine.cache_clear()


@pytest.fixture
def client() -> TestClient:
    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c
