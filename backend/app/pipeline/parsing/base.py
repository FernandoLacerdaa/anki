from typing import Protocol

from pydantic import BaseModel


class ParsedPage(BaseModel):
    page_number: int
    text: str
    source: str  # "text_layer" | "ocr"


class DocumentParserClient(Protocol):
    def parse(self, file_bytes: bytes, content_type: str) -> list[ParsedPage]: ...
