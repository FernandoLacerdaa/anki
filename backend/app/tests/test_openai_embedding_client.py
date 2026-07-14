from unittest.mock import MagicMock

from app.core.embeddings.openai_client import OpenAIEmbeddingClient


def test_embed_returns_vectors_from_api_response(monkeypatch):
    fake_item_a = MagicMock(embedding=[0.1, 0.2, 0.3])
    fake_item_b = MagicMock(embedding=[0.4, 0.5, 0.6])
    fake_response = MagicMock(data=[fake_item_a, fake_item_b])

    client = OpenAIEmbeddingClient(api_key="fake-key", model_name="text-embedding-3-small")
    monkeypatch.setattr(client._client.embeddings, "create", MagicMock(return_value=fake_response))

    result = client.embed(["concept one", "concept two"])

    assert result == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
    client._client.embeddings.create.assert_called_once_with(
        model="text-embedding-3-small", input=["concept one", "concept two"]
    )
