from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.core.queue.base import TaskQueue
from app.core.storage.base import ObjectStorageClient
from app.dependencies import get_db, get_storage_client, get_task_queue
from app.db.models import Document
from app.pipeline.ingest import process_document
from app.schemas.document import DocumentResponse

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile,
    db: Session = Depends(get_db),
    storage: ObjectStorageClient = Depends(get_storage_client),
    task_queue: TaskQueue = Depends(get_task_queue),
) -> Document:
    user = get_or_create_default_user(db)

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

    task_queue.enqueue(process_document, document.id)
    return document


@router.get("", response_model=list[DocumentResponse])
async def list_documents(db: Session = Depends(get_db)) -> list[Document]:
    """Backs the Android companion app's document history screen (FINAL_STEP Part 3) — most
    recently uploaded first. Ordered by (uploaded_at, id) rather than uploaded_at alone: two
    uploads within the same second (SQLite's DateTime resolution; possible on any backend under
    concurrent/scripted uploads) would otherwise have undefined relative order."""
    user = get_or_create_default_user(db)
    return (
        db.query(Document)
        .filter(Document.user_id == user.id)
        .order_by(Document.uploaded_at.desc(), Document.id.desc())
        .all()
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: str, db: Session = Depends(get_db)) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document
