FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./

RUN pip install --no-cache-dir .

COPY src/ src/

RUN mkdir -p /app/uploads /app/data

ENV UPLOAD_DIR=/app/uploads
ENV DATABASE_URL=sqlite+aiosqlite:///app/data/matchcraft.db

EXPOSE 8000

CMD ["uvicorn", "src.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
