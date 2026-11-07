import smtplib
from email.message import EmailMessage


class SmtpEmailClient:
    """Any SMTP provider (Amazon SES, Postmark, Resend, Gmail…) — STARTTLS on the given port."""

    def __init__(self, host: str, port: int, username: str | None, password: str | None, sender: str) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.sender = sender

    def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(self.host, self.port, timeout=15) as smtp:
            smtp.starttls()
            if self.username:
                smtp.login(self.username, self.password or "")
            smtp.send_message(message)
