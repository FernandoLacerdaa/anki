from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.db.models import Document, Folder
from app.dependencies import get_db
from app.schemas.folder import FolderCreate, FolderRename, FolderResponse

router = APIRouter(prefix="/folders", tags=["folders"])


def _counts(db: Session, user_id: str) -> dict[str, int]:
    """Study spaces per folder, for every folder, in one grouped query — a library with twenty
    shelves must not cost twenty COUNTs."""
    rows = (
        db.query(Document.folder_id, func.count(Document.id))
        .filter(
            Document.user_id == user_id,
            Document.deleted_at.is_(None),
            Document.folder_id.isnot(None),
        )
        .group_by(Document.folder_id)
        .all()
    )
    return {folder_id: count for folder_id, count in rows}


@router.get("", response_model=list[FolderResponse])
async def list_folders(db: Session = Depends(get_db)) -> list[FolderResponse]:
    """Every shelf, newest last, with how many spaces sit on each."""
    user = get_or_create_default_user(db)
    counts = _counts(db, user.id)
    folders = (
        db.query(Folder)
        .filter(Folder.user_id == user.id)
        .order_by(Folder.created_at.asc(), Folder.id.asc())
        .all()
    )
    return [
        FolderResponse(
            id=f.id,
            name=f.name,
            study_space_count=counts.get(f.id, 0),
            created_at=f.created_at,
        )
        for f in folders
    ]


@router.post("", response_model=FolderResponse, status_code=201)
async def create_folder(request: FolderCreate, db: Session = Depends(get_db)) -> FolderResponse:
    user = get_or_create_default_user(db)
    name = request.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="A folder needs a name")

    folder = Folder(user_id=user.id, name=name)
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return FolderResponse(id=folder.id, name=folder.name, study_space_count=0, created_at=folder.created_at)


@router.patch("/{folder_id}", response_model=FolderResponse)
async def rename_folder(folder_id: str, request: FolderRename, db: Session = Depends(get_db)) -> FolderResponse:
    user = get_or_create_default_user(db)
    folder = db.get(Folder, folder_id)
    if folder is None or folder.user_id != user.id:
        raise HTTPException(status_code=404, detail="Folder not found")

    name = request.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="A folder needs a name")
    folder.name = name
    db.commit()
    db.refresh(folder)
    return FolderResponse(
        id=folder.id,
        name=folder.name,
        study_space_count=_counts(db, user.id).get(folder.id, 0),
        created_at=folder.created_at,
    )


@router.delete("/{folder_id}", status_code=204)
async def delete_folder(folder_id: str, db: Session = Depends(get_db)) -> None:
    """Removes the shelf. The books stay.

    Deleting a folder unfiles its Study Spaces rather than deleting them — destructive-by-
    association is a trap, and a student tidying their library must never lose a term's worth of
    material because a shelf looked empty. Deleting the material itself is a separate, explicit
    act (DELETE /study-spaces/{id}), which asks for confirmation in the UI.
    """
    user = get_or_create_default_user(db)
    folder = db.get(Folder, folder_id)
    if folder is None or folder.user_id != user.id:
        raise HTTPException(status_code=404, detail="Folder not found")

    db.query(Document).filter(Document.folder_id == folder_id).update(
        {Document.folder_id: None}, synchronize_session=False
    )
    db.delete(folder)
    db.commit()
