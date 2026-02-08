from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import date

class DishItem(BaseModel):
    name: str
    quantity: int = 1
    price: Optional[float] = None
    options: List[str] = []

class TicketInfo(BaseModel):
    restaurant_name: Optional[str] = None
    display_id: Optional[str] = None
    platform: Optional[str] = None
    order_date: Optional[str] = None
    customer_name: Optional[str] = None
    payment_method: Optional[str] = None       # ✨ NEW
    total: Optional[float] = None
    currency: str = "EUR"
    dishes: List[DishItem] = []
    raw_text: str = Field("", description="Full OCR text for debugging")

class TicketResponse(BaseModel):
    success: bool
    ticket: Optional[TicketInfo] = None
    error: Optional[str] = None
    processing_time_ms: Optional[float] = None  # ✨ NEW

class ImageUrlRequest(BaseModel):
    image_url: str

