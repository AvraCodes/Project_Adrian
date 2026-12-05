"""
Screenshot endpoint.

Big picture: pages store opaque screenshot keys, not filesystem paths. This route resolves
the key inside the configured media store and serves only files within that directory.
New screenshots are JPEGs; PNGs from scans before M9 are still served, each with its own type.
"""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from adrian.config import get_settings
from adrian.storage.media import InvalidMediaKey, LocalMediaStore, content_type_for

router = APIRouter(tags=["media"])


@router.get("/media/{key:path}", responses={404: {"description": "Screenshot not found."}})
def get_media(key: str) -> FileResponse:
    """Serve a stored screenshot by key; invalid or missing keys look the same to callers."""
    store = LocalMediaStore(get_settings().media_dir)
    try:
        path = store.path_for(key)
    except InvalidMediaKey as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Screenshot not found.") from error
    # Only screenshot files are served (by extension), each with its own content type.
    media_type = content_type_for(key)
    if media_type is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Screenshot not found.")
    return FileResponse(path, media_type=media_type)
