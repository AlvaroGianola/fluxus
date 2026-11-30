from sqlalchemy import create_engine

from app.db import get_engine


def test_live_responde_sin_base(client):
    r = client.get("/api/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_con_base_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["db"] == "ok"
    assert body["version"]


def test_health_con_base_caida_devuelve_503(client):
    caida = create_engine(
        "postgresql+psycopg://x:x@127.0.0.1:1/x", connect_args={"connect_timeout": 1}
    )
    client.app.dependency_overrides[get_engine] = lambda: caida
    r = client.get("/api/health")
    assert r.status_code == 503
    assert r.json()["db"] == "error"


def test_docs_disponibles(client):
    assert client.get("/api/openapi.json").status_code == 200
