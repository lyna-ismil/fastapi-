FROM python:3.11-slim

WORKDIR /app

# System deps for OpenCV and PaddleOCR
RUN apt-get update && \
    apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Pre-download OCR models at build time to avoid runtime delays/errors
# We set env vars to ensure we use the same config as production
ENV RECEIPT_OCR_LANG=en
ENV RECEIPT_OCR_USE_ANGLE_CLS=True
RUN python -c "from ocr_engine import get_ocr_model; get_ocr_model()"

EXPOSE 8000

# Healthcheck to ensure container is ready
HEALTHCHECK CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
