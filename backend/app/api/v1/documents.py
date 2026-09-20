import uuid
from pathlib import PurePosixPath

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

    filename = PurePosixPath(file.filename or "untitled").name or "untitled"

    # The id is generated here rather than left to the model's flush-time default because the
    # storage key needs it *before* the object is written. Keying on (user, filename) alone made
    # the key non-unique: re-uploading a file with a name already used silently overwrote the
    # previous upload's blob, leaving two rows pointing at one object — and deleting either Study
    # Space then purged the survivor's file too. The filename is kept in the key purely so the
    # bucket stays human-browsable; uniqueness comes from the id.
    document_id = str(uuid.uuid4())

    document = Document(
        id=document_id,
        user_id=user.id,
        filename=filename,
        storage_key=f"documents/{user.id}/{document_id}/{filename}",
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
