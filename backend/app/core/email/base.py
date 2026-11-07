from typing import Protocol


class EmailClient(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...
