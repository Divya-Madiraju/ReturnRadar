"""Quality control inspection, defect tracking, and inspection photo upload endpoints."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import DomainNotFoundError
from app.core.rbac import require_permissions
from app.models.auth import User
from app.models.operations import ProductInspection
from app.schemas.operations import DefectOut, InspectionCreate, InspectionOut
from app.services import inspection_service, upload_service

router = APIRouter(prefix="/inspections", tags=["inspections"])


@router.get("")
def get_inspections(
    decision: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return inspection_service.list_inspections(db, decision=decision, limit=limit)


@router.post("", response_model=InspectionOut, status_code=201)
def post_inspection(
    payload: InspectionCreate,
    actor: User = Depends(require_permissions("inspections:write")),
    db: Session = Depends(get_db),
) -> InspectionOut:
    return inspection_service.create_inspection(db, payload=payload, actor=actor)


@router.get("/defects", response_model=list[DefectOut])
def get_defects(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[DefectOut]:
    return inspection_service.list_defects(db, limit=limit)


@router.post("/{inspection_id}/photos", status_code=201)
async def upload_inspection_photo(
    inspection_id: uuid.UUID,
    file: UploadFile = File(...),
    _: User = Depends(require_permissions("inspections:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    insp = db.get(ProductInspection, inspection_id)
    if insp is None:
        raise DomainNotFoundError("Inspection record not found")
    raw = await file.read()
    meta = upload_service.store_verified_upload(
        filename=file.filename or "photo.png",
        content_type=file.content_type or "",
        content=raw,
        subdir=f"inspections/{inspection_id}",
    )
    paths = list(insp.photo_paths or [])
    paths.append(str(meta["stored_path"]))
    insp.photo_paths = paths
    db.commit()
    return meta
