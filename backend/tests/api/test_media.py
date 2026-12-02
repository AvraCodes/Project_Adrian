"""
Media route tests.

Big picture: the API returns only screenshot bytes beneath the configured store and turns
unknown or escaping keys into the same not-found response.
"""

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from adrian.config import get_settings
from adrian.storage.media import LocalMediaStore


def test_media_route_serves_a_png(client: TestClient, monkeypatch: MonkeyPatch, tmp_path) -> None:
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()
    store = LocalMediaStore(tmp_path)
    store.put("scan.png", b"test png", "image/png")

    response = client.get("/media/scan.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == b"test png"


def test_media_route_rejects_path_traversal(
    client: TestClient, monkeypatch: MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()

    response = client.get("/media/%2E%2E%2Fsecret.png")

    assert response.status_code == 404
    assert response.json() == {"detail": "Screenshot not found."}
