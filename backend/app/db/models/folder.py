import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class Folder(Base):
    """A shelf in the library. Purely organizational.

    A Folder groups Study Spaces so a student with thirty uploads can find things; it is NOT a
    learning concept and must never become one. The Study Space is the learning boundary
    (NEW_STRUCTURE.MD §5): concepts, the learning path, the student model and the Teacher Agent's
    context are all scoped to one space, and putting two spaces on the same shelf changes none of
    that. Nothing in `app/pipeline/` may read this table — if a folder id ever reaches the
    orchestrator, folders have silently reintroduced the cross-subject mixing that architecture
    removed. `test_study_space_isolation.py` asserts this.

    Flat and single-membership by design: a space has at most one folder, folders do not nest.
    Tags and hierarchies are a different, larger feature, and "I want my files organized" does not
    ask for them.
    """

    __tablename__ = "folders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
