FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . .

# sentence-transformers (and the PyTorch it needs) is an OPTIONAL extra now — only required if
# EMBEDDING_PROVIDER=sentence_transformers. Default path here assumes EMBEDDING_PROVIDER=openai
# (API-based embeddings, no local ML compute/PyTorch download at all). To use local embeddings
# instead, change this line to: pip install --no-cache-dir -e ".[local-embeddings]"
RUN pip install --no-cache-dir -e .

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
