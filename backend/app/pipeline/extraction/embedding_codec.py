import json


def encode_embedding(vector: list[float]) -> bytes:
    return json.dumps(vector).encode("utf-8")


def decode_embedding(data: bytes) -> list[float]:
    return json.loads(data.decode("utf-8"))
