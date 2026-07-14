from sqlalchemy.orm import Session

from app.db.models import User


def get_or_create_default_user(db: Session) -> User:
    """MVP runs single-user, no auth yet — schema already supports more (see design doc §12)."""
    user = db.query(User).filter(User.email == "default@local").first()
    if user is None:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user
