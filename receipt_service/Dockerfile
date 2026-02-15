FROM python:3.11-slim

WORKDIR /app

# System deps for DocTR (OpenCV + WeasyPrint/Cairo if needed)
# Installing strict dependencies: libgl1, libglib2.0-0, libsm6, libxext6, libxrender-dev, libcairo2, libpango-1.0-0, libpangocairo-1.0-0
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libsm6 libxext6 libxrender-dev \
    libcairo2 libpango-1.0-0 libpangocairo-1.0-0 \
    curl && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Pre-download DocTR models (db_resnet50 + crnn_vgg16_bn)
# This avoids runtime downloads on first request
ENV DOCTR_CACHE_DIR=/root/.cache/doctr
RUN python -c "from doctr.models import ocr_predictor; ocr_predictor(det_arch='db_resnet50', reco_arch='crnn_vgg16_bn', pretrained=True)"

EXPOSE 8000

# Healthcheck
HEALTHCHECK CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
