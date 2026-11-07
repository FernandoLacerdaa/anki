import structlog

logger = structlog.get_logger()


class ConsoleEmailClient:
    """Local development: the email is written to the server log instead of being sent, so a
    password-reset code can be read with `make logs` without configuring a mail provider."""

    def send(self, to: str, subject: str, body: str) -> None:
        logger.info("email.console", to=to, subject=subject, body=body)
