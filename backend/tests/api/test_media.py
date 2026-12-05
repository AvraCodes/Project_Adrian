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


def test_media_route_serves_a_jpeg_and_still_serves_an_old_png(
    client: TestClient, monkeypatch: MonkeyPatch, tmp_path
) -> None:
    """M9 D1: new screenshots are JPEGs; PNGs saved before M9 keep displaying."""
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()
    store = LocalMediaStore(tmp_path)
    store.put("scans/new/pages/1.jpg", b"\xff\xd8 new", "image/jpeg")
    store.put("scans/old/pages/1.png", b"\x89PNG old", "image/png")

    new = client.get("/media/scans/new/pages/1.jpg")
    old = client.get("/media/scans/old/pages/1.png")

    assert new.status_code == 200 and new.headers["content-type"] == "image/jpeg"
    assert new.content == b"\xff\xd8 new"
    assert old.status_code == 200 and old.headers["content-type"] == "image/png"


def test_media_route_serves_only_screenshot_files(
    client: TestClient, monkeypatch: MonkeyPatch, tmp_path
) -> None:
    """A file in the store that isn't a screenshot (by extension) is never served."""
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()
    (tmp_path / "notes.txt").write_text("not a screenshot")

    response = client.get("/media/notes.txt")

    assert response.status_code == 404
