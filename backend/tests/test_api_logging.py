"""Tests for the JSON request logging middleware."""

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
import logging
import json

from api.logging_mw import install_logging, LOGGER_NAME


def test_plain(caplog):
    app = FastAPI()
    install_logging(app)

    @app.get("/plain")
    def plain() -> dict[str, str]:
        return {"ok": "yes"}

    client = TestClient(app, raise_server_exceptions=False)
    caplog.set_level(logging.INFO, logger="r718.api")
    response = client.get("/plain?secret=1")
    assert response.status_code == 200

    # Exactly one record from logger "r718.api"
    assert len(caplog.records) == 1
    record = caplog.records[0]
    payload = json.loads(record.getMessage())

    assert payload["event"] == "request"
    assert payload["method"] == "GET"
    assert payload["path"] == "/plain"
    assert payload["status"] == 200
    assert isinstance(payload["duration_ms"], (int, float))
    assert payload["duration_ms"] >= 0
    # "secret" must not appear in the log message
    message = record.getMessage()
    assert "secret" not in message


def test_tagged(caplog):
    app = FastAPI()
    install_logging(app)

    @app.get("/tagged")
    def tagged(request: Request) -> dict[str, str]:
        request.state.log_fields = {
            "topology_id": "simple_stage",
            "cache": "miss",
            "status": 999,
        }
        return {"ok": "yes"}

    client = TestClient(app)
    caplog.set_level(logging.INFO, logger="r718.api")
    response = client.get("/tagged")
    assert response.status_code == 200

    assert len(caplog.records) == 1
    record = caplog.records[0]
    payload = json.loads(record.getMessage())

    assert payload["status"] == 200
    # The colliding extra key "status" should be ignored
    assert payload["topology_id"] == "simple_stage"
    assert payload["cache"] == "miss"


def test_boom(caplog):
    app = FastAPI()
    install_logging(app)

    @app.get("/boom")
    def boom() -> dict[str, str]:
        raise RuntimeError("boom")

    client = TestClient(app, raise_server_exceptions=False)
    caplog.set_level(logging.ERROR, logger="r718.api")
    response = client.get("/boom")
    assert response.status_code == 500

    # One record at ERROR level
    error_records = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(error_records) == 1
    record = error_records[0]
    payload = json.loads(record.getMessage())

    assert payload["status"] == 500
    assert payload["error"] == "RuntimeError"


def test_404(caplog):
    app = FastAPI()
    install_logging(app)

    @app.get("/plain")
    def plain() -> dict[str, str]:
        return {"ok": "yes"}

    client = TestClient(app)
    caplog.set_level(logging.INFO, logger="r718.api")
    response = client.get("/nope")
    assert response.status_code == 404

    assert len(caplog.records) == 1
    record = caplog.records[0]
    payload = json.loads(record.getMessage())

    assert payload["status"] == 404