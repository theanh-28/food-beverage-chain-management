FROM python:3.12-slim
WORKDIR /app

# Sao chép manifest trước để lớp dependency được tái sử dụng khi chỉ đổi mã nguồn.
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.13.7 \
    && uv sync --locked --extra dev --no-install-project

ENV PATH="/app/.venv/bin:$PATH"
COPY . .
# Cài project sau khi copy source; dependency đã được cache ở lớp trước.
RUN uv sync --locked --extra dev
EXPOSE 8000
CMD ["sh", "-c", "uv run --locked python scripts/migrate.py && uv run --locked uvicorn app.main:app --host 0.0.0.0 --port 8000"]
