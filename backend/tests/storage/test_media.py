"""
Media store tests.

Big picture: screenshot keys resolve below one store root even when the process starts from
another folder; traversal and symlink escapes are refused before any file is read or written.
"""

from pathlib import Path

import pytest

from adrian.storage.media import REPO_ROOT, InvalidMediaKey, LocalMediaStore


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
