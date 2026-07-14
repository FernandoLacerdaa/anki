import fitz  # PyMuPDF

from app.pipeline.parsing.base import ParsedPage


class TextLayerPdfParser:
    """Extracts a PDF's embedded text layer — free, no OCR needed. Pages with too little
    text (scanned/image pages mixed into an otherwise text-layer PDF) are reported with empty
    text so the orchestrator (factory.py) can fall back to OCR for just those pages."""

    def parse(self, file_bytes: bytes, content_type: str) -> list[ParsedPage]:
        pages: list[ParsedPage] = []
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            for index, page in enumerate(doc):
                text = page.get_text().strip()
                pages.append(ParsedPage(page_number=index + 1, text=text, source="text_layer"))
        return pages

    def render_page_to_png(self, file_bytes: bytes, page_number: int, dpi: int = 200) -> bytes:
        """Rasterizes one page for OCR fallback — avoids needing poppler/pdf2image."""
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            page = doc[page_number - 1]
            pixmap = page.get_pixmap(dpi=dpi)
            return pixmap.tobytes("png")

    def page_count(self, file_bytes: bytes) -> int:
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            return doc.page_count
