"""
Screenshot media storage.

Big picture: the scanner saves screenshot bytes through this interface and records only the
returned key in Postgres. The API uses the same local store to serve `/media/{key}` in v1.
Relative media folders are always anchored at the repository root, regardless of cwd.

Screenshots are JPEGs (`.jpg`, M9 D1); scans from before M9 saved PNGs (`.png`), and those
keep being served until retention deletes them. The file extension decides the content type.
"""

from __future__ import annotations

import shutil
from pathlib import Path, PurePosixPath
from typing import Protocol
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[4]

# The only kinds of file the store holds, by key extension. New screenshots are JPEGs; the
# PNG entry keeps screenshots saved before M9 working.
CONTENT_TYPES = {".jpg": "image/jpeg", ".png": "image/png"}


class InvalidMediaKey(ValueError):
    """A media key is malformed or would escape the configured store folder."""


def content_type_for(key: str) -> str | None:
    """The content type a key is served with, from its extension; None for any other file."""
    return CONTENT_TYPES.get(PurePosixPath(key.lower()).suffix)


class MediaStore(Protocol):
    """Operations the scanner and cleanup task need from a media backend."""

    def put(self, key: str, content: bytes, content_type: str) -> str:
        """Save bytes and return their stable key."""

    def url(self, key: str) -> str:
        """Return the URL the API uses to serve a saved object."""

    def delete(self, key: str) -> None:
        """Delete an object by key; deleting a missing object is safe."""

    def delete_prefix(self, prefix: str) -> None:
        """Delete every object under a folder-like prefix, e.g. one scan's screenshots."""


class LocalMediaStore:
    """Store media beneath one resolved folder on the local filesystem."""

    def __init__(self, media_dir: str | Path) -> None:
        configured_path = Path(media_dir).expanduser()
        root_path = (
            configured_path if configured_path.is_absolute() else REPO_ROOT / configured_path
        )
        self.root = root_path.resolve()

    def path_for(self, key: str) -> Path:
        """Resolve a key safely and refuse absolute paths, traversal and escaping symlinks."""
        if not key or "\\" in key or "\x00" in key:
            raise InvalidMediaKey("invalid media key")
        relative = PurePosixPath(key)
        if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
            raise InvalidMediaKey("invalid media key")
        target = (self.root / Path(*relative.parts)).resolve()
        if not target.is_relative_to(self.root):
            raise InvalidMediaKey("media key escapes the configured store")
        return target

    def put(self, key: str, content: bytes, content_type: str) -> str:
        """Create parent folders, store the bytes, and return the same opaque key."""
        # The key's extension must match the bytes' type, because it is what the media route
        # later uses to tell the browser what the file is.
        if content_type_for(key) != content_type:
            raise ValueError("LocalMediaStore stores .jpg (JPEG) and .png (PNG) screenshots only")
        target = self.path_for(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return key

    def url(self, key: str) -> str:
        """Return a stable API path after validating the key."""
        self.path_for(key)
        return f"/media/{quote(key, safe='/')}"

    def delete(self, key: str) -> None:
        """Remove one saved screenshot if it exists."""
        self.path_for(key).unlink(missing_ok=True)

    def delete_prefix(self, prefix: str) -> None:
        """Remove a whole folder of media (e.g. `scans/{id}`); a missing folder is fine."""
        # path_for refuses traversal, so this can never delete outside the store.
        target = self.path_for(prefix.rstrip("/"))
        if target == self.root:
            raise InvalidMediaKey("refusing to delete the whole media store")
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink(missing_ok=True)
