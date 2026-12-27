FROM python:3.13-slim
WORKDIR /app
ENV PYTHONPATH=/app/backend PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY scripts scripts
COPY migrations migrations
COPY data data
COPY alembic.ini .
CMD ["sh","-c","alembic upgrade head && exec uvicorn cine.api:app --host 0.0.0.0 --port 8000"]
