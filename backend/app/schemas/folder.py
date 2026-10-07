from datetime import datetime

from pydantic import BaseModel, Field


class FolderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)


class FolderRename(BaseModel):
    name: str = Field(min_length=1, max_length=128)


class FolderResponse(BaseModel):
    """A shelf, plus how much is on it — the library needs the count to render a folder row and
    should not have to make a second call per folder to get it."""

    id: str
    name: str
    study_space_count: int
    created_at: datetime


class MoveToFolder(BaseModel):
    """`null` unfiles the space rather than deleting anything."""

    folder_id: str | None = None
