from app.config import get_settings
from app.pipeline.parsing.base import ParsedPage
from app.pipeline.parsing.text_pdf_parser import TextLayerPdfParser

_MIN_TEXT_LAYER_CHARS = 20  # below this, treat the page as scanned and fall back to OCR


def _get_ocr_parser():
    settings = get_settings()
    if settings.ocr_backend == "llm_vision":
        from app.pipeline.parsing.ocr_llm_vision_parser import LlmVisionOcrParser

        return LlmVisionOcrParser()

    from app.pipeline.parsing.ocr_tesseract_parser import TesseractOcrParser

    return TesseractOcrParser()


def parse_document(file_bytes: bytes, content_type: str) -> list[ParsedPage]:
    """PDFs: try the free embedded text layer first, falling back to OCR only for pages that
    turn out to be scanned/image content. Images: always OCR. This is the one place that
    decides between the two — callers never branch on content_type themselves."""
    if content_type != "application/pdf":
        return _get_ocr_parser().parse(file_bytes, content_type)

    pages = TextLayerPdfParser().parse(file_bytes, content_type)
    ocr_parser = None
    resolved_pages: list[ParsedPage] = []
    for page in pages:
        if len(page.text) >= _MIN_TEXT_LAYER_CHARS:
            resolved_pages.append(page)
            continue
        ocr_parser = ocr_parser or _get_ocr_parser()
        resolved_pages.append(ocr_parser.parse_single_page(file_bytes, page.page_number))
    return resolved_pages
