FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    KB_ROOT=/knowledge \
    KB_BIND=0.0.0.0 \
    KB_PORT=8000 \
    KB_ALLOW_INDEX_WRITE=0

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY TECHNICAL_MANUAL.md README.md USER_START_HERE.md ./
COPY skills ./skills
COPY src ./src

EXPOSE 8000

CMD ["uvicorn", "kb.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
