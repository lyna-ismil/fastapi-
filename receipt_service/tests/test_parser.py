"""tests/test_parser.py — Unit tests for ticket_parser."""
import pytest
from receipt_service.ticket_parser import parse_ticket

# ── Mock Data ─────────────────────────────────────────────────

# 1. Standard Tunisian Restaurant Receipt (Millimes, TND)
TUNISIAN_RECEIPT = [
    {"text": "RESTAURANT LE PHARE", "bbox": [], "confidence": 0.99},
    {"text": "Ticket N° 12345", "bbox": [], "confidence": 0.99},
    {"text": "Salade Tunisienne    8.500", "bbox": [], "confidence": 0.99}, # 8.5 DT
    {"text": "2x Brik              6.000", "bbox": [], "confidence": 0.99}, # 6.0 DT
    {"text": "Total               14.500 TND", "bbox": [], "confidence": 0.99},
]

# 2. Keytchens / Digital Receipt (Date in URL)
KEYTCHENS_RECEIPT = [
    {"text": "Keytchens", "bbox": [], "confidence": 0.99},
    {"text": "Order #999", "bbox": [], "confidence": 0.99},
    {"text": "Pizza Margherita    12.000", "bbox": [], "confidence": 0.99},
    {"text": "Total               12.000", "bbox": [], "confidence": 0.99},
]
KEYTCHENS_URL = "https://cdn.keytchens.com/orders/summary_2026-02-06.jpg"


def test_tunisian_currency_parsing():
    ticket = parse_ticket(TUNISIAN_RECEIPT)
    assert ticket.currency == "TND"
    assert ticket.total == 14.500
    assert len(ticket.dishes) == 2
    # Check first dish
    dish1 = ticket.dishes[0]
    assert dish1.name == "Salade Tunisienne"
    assert dish1.price == 8.5
    # Check second dish
    dish2 = ticket.dishes[1]
    assert dish2.name == "Brik"
    assert dish2.price == 6.0
    assert dish2.quantity == 2

def test_date_from_url_fallback():
    # Receipt text has no date, but URL does
    ticket = parse_ticket(KEYTCHENS_RECEIPT, filename_or_url=KEYTCHENS_URL)
    assert ticket.platform == "Keytchens"
    assert ticket.restaurant_name == "Keytchens" # Platform used as name fallback
    assert ticket.order_date == "2026-02-06"
    assert ticket.total == 12.0

def test_generic_grocery_format():
    # Monoprix / General store
    lines = [
        {"text": "Monoprix", "bbox": [], "confidence": 0.99},
        {"text": "LAIT 1L              1.350", "bbox": [], "confidence": 0.99},
        {"text": "PAIN                 0.250", "bbox": [], "confidence": 0.99},
        {"text": "TOTAL A PAYER        1.600", "bbox": [], "confidence": 0.99},
    ]
    ticket = parse_ticket(lines)
    assert ticket.platform == "Monoprix"
    assert ticket.total == 1.6
    assert len(ticket.dishes) == 2
    assert ticket.dishes[0].name == "LAIT 1L"
    assert ticket.dishes[0].price == 1.350
