"""
FastAPI service: Search Ticket Informations

Accepts a file path or uploaded image, runs OCR, and returns
structured ticket data (restaurant name, display ID, platform, dishes).

Run with:
    uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import RedirectResponse

from .config import settings
from .schemas import ImageUrlRequest, TicketResponse
from .ocr_engine import run_ocr, image_from_path, image_from_bytes, image_from_url, get_ocr_model
from .ticket_parser import parse_ticket

# ── Logging Setup ─────────────────────────────────────────────
logging.basicConfig(
    level=settings.log_level,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s' if settings.log_format == "text" 
           else '{"time": "%(asctime)s", "name": "%(name)s", "level": "%(levelname)s", "message": "%(message)s"}'
)
logger = logging.getLogger(__name__)


# ── Lifespan Context Manager ──────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Pre-load resources and clean up on shutdown."""
    logger.info("Starting up Receipt Service...")
    # Warm up OCR model
    get_ocr_model()
    logger.info("OCR model loaded and ready.")
    yield
    logger.info("Shutting down Receipt Service...")


app = FastAPI(
    title="Receipt Ticket Extraction API",
    description="Extract structured information from delivery/restaurant receipts",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Root Redirect ─────────────────────────────────────────────
@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/docs")


# ── Health check ──────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok"}


# ── POST /tickets/extract — from URL ─────────────────────────
@app.post("/tickets/extract", response_model=TicketResponse)
async def extract_from_url(req: ImageUrlRequest):
    """
    Extract ticket info from a receipt image URL (e.g. CDN link).
    """
    start_time = time.time()
    try:
        image = image_from_url(req.image_url)
        lines = run_ocr(image)

        if not lines:
            processing_time = (time.time() - start_time) * 1000
            return TicketResponse(
                success=False, 
                error="No text detected in image.",
                processing_time_ms=processing_time
            )

        # Pass image_url for date fallback extraction
        ticket = parse_ticket(lines, filename_or_url=req.image_url)
        processing_time = (time.time() - start_time) * 1000
        
        return TicketResponse(
            success=True, 
            ticket=ticket,
            processing_time_ms=processing_time
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error during extraction")
        raise HTTPException(status_code=500, detail=str(e))


# ── POST /tickets/upload — from file upload ──────────────────
@app.post("/tickets/upload", response_model=TicketResponse)
async def extract_from_upload(file: UploadFile = File(...)):
    """
    Extract ticket info from an uploaded receipt image.
    ACCEPTS: JPEG, PNG, BMP, TIFF, WEBP
    """
    start_time = time.time()
    
    # Basic mime type check (can be improved with python-magic if needed)
    allowed_types = {"image/jpeg", "image/png", "image/bmp", "image/tiff", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. Use JPEG/PNG.",
        )

    try:
        contents = await file.read()
        if len(contents) > settings.max_image_bytes:
             raise HTTPException(status_code=413, detail="Image too large")

        image = image_from_bytes(contents)
        lines = run_ocr(image)

        if not lines:
            processing_time = (time.time() - start_time) * 1000
            return TicketResponse(
                success=False, 
                error="No text detected in image.",
                processing_time_ms=processing_time
            )

        # Pass filename for date fallback extraction
        ticket = parse_ticket(lines, filename_or_url=file.filename)
        processing_time = (time.time() - start_time) * 1000
        
        return TicketResponse(
            success=True, 
            ticket=ticket,
            processing_time_ms=processing_time
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error during extraction")
        raise HTTPException(status_code=500, detail=str(e))
