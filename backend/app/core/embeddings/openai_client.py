from openai import OpenAI


class OpenAIEmbeddingClient:
    """Embeddings via API instead of a locally-run model — no local ML compute needed, at the
    cost of a per-call API fee and a network round-trip. `EmbeddingClient.embed` is synchronous
    (called from inside otherwise-sync resolver code, e.g. ConceptResolver.resolve), so this
    uses the sync `OpenAI` client, not `AsyncOpenAI`."""

    def __init__(self, api_key: str | None, model_name: str) -> None:
        self._client = OpenAI(api_key=api_key)
        self._model_name = model_name

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embeddings.create(model=self._model_name, input=texts)
        return [item.embedding for item in response.data]
