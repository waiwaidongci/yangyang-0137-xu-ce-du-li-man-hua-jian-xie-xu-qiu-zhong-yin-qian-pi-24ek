from fastapi import APIRouter, Depends

from domain.edition_register import create_edition, public_editions
from domain.publication_forms import EditionSheet
from foundation.auth import require
from foundation.db import transaction

router = APIRouter(prefix="/editions", tags=["连载卷册"])


@router.post("", status_code=201)
def new_edition(sheet: EditionSheet, actor=Depends(require("reviewer"))):
    with transaction() as conn:
        return create_edition(conn, sheet)


@router.get("")
def catalogue(actor=Depends(require())):
    with transaction() as conn:
        return public_editions(conn)
