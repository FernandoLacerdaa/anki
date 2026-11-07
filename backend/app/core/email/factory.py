from app.config import get_settings
from app.core.email.base import EmailClient


def get_email_client() -> EmailClient:
    """Resolved from settings on every call, like the other factories, so tests can swap it."""
    settings = get_settings()

    if settings.email_backend == "console":
        from app.core.email.console_email import ConsoleEmailClient

        return ConsoleEmailClient()

    if settings.email_backend == "smtp":
        from app.core.email.smtp_email import SmtpEmailClient

        if not settings.smtp_host:
            raise ValueError("EMAIL_BACKEND=smtp needs SMTP_HOST")
        return SmtpEmailClient(
            host=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_username,
            password=settings.smtp_password,
            sender=settings.email_from,
        )

    raise ValueError(f"Unknown EMAIL_BACKEND: {settings.email_backend}")
