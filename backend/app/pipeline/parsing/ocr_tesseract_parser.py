import io

import pytesseract
from PIL import Image

from app.pipeline.parsing.base import ParsedPage
from app.pipeline.parsing.text_pdf_parser import TextLayerPdfParser


class TesseractOcrParser:
    """Default OCR_BACKEND. Requires the system `tesseract` binary (not pip-installable) —
    see docs/design-doc.md limitations. PDF pages are rasterized via PyMuPDF (no poppler
    dependency); plain images are OCR'd directly."""

    def __init__(self) -> None:
        self._pdf_renderer = TextLayerPdfParser()

    def parse(self, file_bytes: bytes, content_type: str) -> list[ParsedPage]:
        if content_type == "application/pdf":
            return self._parse_scanned_pdf(file_bytes)
        return self._parse_image(file_bytes)

    def _parse_image(self, file_bytes: bytes) -> list[ParsedPage]:
        image = Image.open(io.BytesIO(file_bytes))
        text = pytesseract.image_to_string(image).strip()
        return [ParsedPage(page_number=1, text=text, source="ocr")]

    def _parse_scanned_pdf(self, file_bytes: bytes) -> list[ParsedPage]:
        page_count = self._pdf_renderer.page_count(file_bytes)
        pages: list[ParsedPage] = []
        for page_number in range(1, page_count + 1):
            png_bytes = self._pdf_renderer.render_page_to_png(file_bytes, page_number)
            image = Image.open(io.BytesIO(png_bytes))
            text = pytesseract.image_to_string(image).strip()
            pages.append(ParsedPage(page_number=page_number, text=text, source="ocr"))
        return pages

    def parse_single_page(self, file_bytes: bytes, page_number: int) -> ParsedPage:
        """Used by the orchestrator to re-OCR one low-text page of an otherwise text-layer PDF."""
        png_bytes = self._pdf_renderer.render_page_to_png(file_bytes, page_number)
        image = Image.open(io.BytesIO(png_bytes))
        text = pytesseract.image_to_string(image).strip()
        return ParsedPage(page_number=page_number, text=text, source="ocr")
