import asyncio
import base64

from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.pipeline.parsing.base import ParsedPage
from app.pipeline.parsing.text_pdf_parser import TextLayerPdfParser

_OCR_PROMPT = "Extract all text from this image verbatim, preserving structure. Output only the extracted text, nothing else."


class LlmVisionOcrParser:
    """OCR_BACKEND=llm_vision — trades the Tesseract system dependency for LLM cost/latency
    when OCR quality matters more (e.g. dense math notation). Builds Anthropic-shaped image
    content blocks; only exercised when LLM_PROVIDER also supports vision (Anthropic/OpenAI) —
    a documented coupling, not a general solution, see docs/design-doc.md limitations."""

    def __init__(self) -> None:
        self._pdf_renderer = TextLayerPdfParser()

    def parse(self, file_bytes: bytes, content_type: str) -> list[ParsedPage]:
        if content_type == "application/pdf":
            page_count = self._pdf_renderer.page_count(file_bytes)
            return [
                self._ocr_image(self._pdf_renderer.render_page_to_png(file_bytes, n), n)
                for n in range(1, page_count + 1)
            ]
        return [self._ocr_image(file_bytes, page_number=1)]

    def parse_single_page(self, file_bytes: bytes, page_number: int) -> ParsedPage:
        """Used by the orchestrator to re-OCR one low-text page of an otherwise text-layer PDF."""
        return self._ocr_image(self._pdf_renderer.render_page_to_png(file_bytes, page_number), page_number)

    def _ocr_image(self, image_bytes: bytes, page_number: int) -> ParsedPage:
        encoded = base64.standard_b64encode(image_bytes).decode("ascii")
        request = GenerationRequest(
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": encoded}},
                        {"type": "text", "text": _OCR_PROMPT},
                    ],
                }
            ],
            max_tokens=2048,
        )
        result = asyncio.run(get_llm_client().generate(request))
        return ParsedPage(page_number=page_number, text=result.text.strip(), source="ocr")
