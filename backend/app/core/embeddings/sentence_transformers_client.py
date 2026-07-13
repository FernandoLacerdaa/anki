from functools import cached_property


class SentenceTransformersEmbeddingClient:
    """Local, CPU-friendly embeddings — no vendor lock-in, no per-call cost. Used for concept
    dedup/merge similarity search at ingestion time."""

    def __init__(self, model_name: str) -> None:
        self._model_name = model_name

    @cached_property
    def _model(self):
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(self._model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts, convert_to_numpy=True).tolist()
