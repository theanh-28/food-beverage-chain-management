FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir uv==0.13.7 && uv sync --locked --extra dev --no-install-project
EXPOSE 8000
CMD ["sh", "-c", "uv run --locked python scripts/migrate.py && uv run --locked uvicorn app.main:app --host 0.0.0.0 --port 8000"]
