"""
The list of DPDP checks Adrian runs.

Big picture: the home page shows what Adrian checks before anyone starts a scan. Titles,
plain descriptions and default severities come straight from each check's CheckMeta in
code, the single source for the product (ARCHITECTURE §7).
"""

from fastapi import APIRouter

from adrian.api.schemas import CheckMetaOut
from adrian.checks import REGISTRY

router = APIRouter(prefix="/api/checks", tags=["checks"])


@router.get("", response_model=list[CheckMetaOut])
def list_checks() -> list[CheckMetaOut]:
    """Every check, in catalogue order (C01, C02, ...)."""
    return [
        CheckMetaOut(**check.meta.model_dump(mode="json")) for _, check in sorted(REGISTRY.items())
    ]
