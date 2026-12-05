"""
Media store tests.

Big picture: screenshot keys resolve below one store root even when the process starts from
another folder; traversal and symlink escapes are refused before any file is read or written.
"""

from pathlib import Path

import pytest

from adrian.storage.media import REPO_ROOT, InvalidMediaKey, LocalMediaStore, content_type_for


def test_relative_store_path_is_anchored_at_repository_root() -> None:
    store = LocalMediaStore("./data/media")

    assert store.root == (REPO_ROOT / "data" / "media").resolve()


def test_store_writes_serves_a_url_and_deletes_a_png(tmp_path: Path) -> None:
    store = LocalMediaStore(tmp_path)
    key = "scan-123.png"

    assert store.put(key, b"png bytes", "image/png") == key
    assert store.url(key) == f"/media/{key}"
    assert store.path_for(key).read_bytes() == b"png bytes"

    store.delete(key)
    assert not store.path_for(key).exists()


@pytest.mark.parametrize("key", ["../secret.png", "/tmp/secret.png", r"..\\secret.png", ""])
def test_store_rejects_path_traversal_keys(tmp_path: Path, key: str) -> None:
    store = LocalMediaStore(tmp_path)

    with pytest.raises(InvalidMediaKey):
        store.path_for(key)


def test_store_rejects_a_symlink_that_escapes_its_root(tmp_path: Path) -> None:
    store = LocalMediaStore(tmp_path / "store")
    outside = tmp_path / "outside"
    outside.mkdir()
    (store.root / "link").parent.mkdir(parents=True)
    (store.root / "link").symlink_to(outside, target_is_directory=True)

    with pytest.raises(InvalidMediaKey):
        store.path_for("link/secret.png")


def test_delete_prefix_removes_one_scan_folder_only(tmp_path: Path) -> None:
    store = LocalMediaStore(tmp_path)
    store.put("scans/a/pages/1.png", b"png", "image/png")
    store.put("scans/b/pages/1.png", b"png", "image/png")

    store.delete_prefix("scans/a")
    store.delete_prefix("scans/missing")

    assert not store.path_for("scans/a").exists()
    assert store.path_for("scans/b/pages/1.png").exists()


@pytest.mark.parametrize("prefix", ["", "/", "..", "scans/../.."])
def test_delete_prefix_refuses_the_store_root_and_traversal(tmp_path: Path, prefix: str) -> None:
    store = LocalMediaStore(tmp_path / "media")
    store.put("scans/a/pages/1.png", b"png", "image/png")

    with pytest.raises(InvalidMediaKey):
        store.delete_prefix(prefix)
    assert store.path_for("scans/a/pages/1.png").exists()


def test_store_saves_jpeg_screenshots_with_a_jpg_key(tmp_path: Path) -> None:
    """M9 D1: new screenshots are JPEGs; the key's extension names the type."""
    store = LocalMediaStore(tmp_path)

    assert store.put("scans/a/pages/1.jpg", b"\xff\xd8jpeg", "image/jpeg") == "scans/a/pages/1.jpg"
    assert content_type_for("scans/a/pages/1.jpg") == "image/jpeg"
    assert content_type_for("scans/old/pages/1.png") == "image/png"
    assert content_type_for("notes.txt") is None


@pytest.mark.parametrize(
    ("key", "content_type"),
    [("1.png", "image/jpeg"), ("1.jpg", "image/png"), ("1.txt", "text/plain"), ("1", "image/png")],
)
def test_store_refuses_a_key_that_does_not_match_its_type(
    tmp_path: Path, key: str, content_type: str
) -> None:
    """A wrong extension would make the media route serve the file as the wrong type."""
    with pytest.raises(ValueError):
        LocalMediaStore(tmp_path).put(key, b"bytes", content_type)
