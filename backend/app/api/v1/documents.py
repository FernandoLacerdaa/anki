from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.storage.base import ObjectStorageClient
from app.dependencies import get_db, get_storage_client
from app.db.models import Document, User
from app.schemas.document import DocumentResponse

router = APIRouter(prefix="/documents", tags=["documents"])


def _get_or_create_default_user(db: Session) -> User:
    """MVP runs single-user, no auth yet — schema already supports more (see design doc §12)."""
    user = db.query(User).filter(User.email == "default@local").first()
    if user is None:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@router.post("", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile,
    db: Session = Depends(get_db),
    storage: ObjectStorageClient = Depends(get_storage_client),
) -> Document:
    user = _get_or_create_default_user(db)

    document = Document(
        user_id=user.id,
        filename=file.filename or "untitled",
        storage_key=f"documents/{user.id}/{file.filename}",
        content_type=file.content_type,
        status="uploaded",
    )
    storage.put(document.storage_key, file.file, content_type=file.content_type)

    db.add(document)
    db.commit()
    db.refresh(document)
    return document


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: str, db: Session = Depends(get_db)) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document
