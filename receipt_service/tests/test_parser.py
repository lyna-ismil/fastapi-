"""tests/test_parser.py — Unit tests for ticket_parser."""

import pytest
from receipt_service.ticket_parser import parse_ticket

# Mock data simulating OCR output
DELIVEROO_LINES = [
    {"text": "Deliveroo", "score": 0.99, "bbox": [[0,0],[100,0],[100,20],[0,20]]},
    {"text": "Tava",      "score": 0.98, "bbox": [[0,20],[100,20],[100,40],[0,40]]},
    {"text": "#8996",     "score": 0.99, "bbox": [[0,40],[100,40],[100,60],[0,60]]},
    {"text": "1x SANDWICH GREC POULET 12.9€", "score": 0.95,
     "bbox": [[0,80],[300,80],[300,100],[0,100]]},
     {"text": "Total 12.90 €", "score": 0.95, "bbox": [[0,120],[300,120],[300,140],[0,140]]},
     {"text": "Paiement par Carte Bancaire", "score": 0.95, "bbox": [[0,160],[300,160],[300,180],[0,180]]}
]

BURGER_KING_PLN = [
    {"text": "Burger King", "score": 0.99, "bbox": [[0,0],[100,0],[100,20],[0,20]]},
    {"text": "Whopper 25.50 zł", "score": 0.95, "bbox": [[0,40],[300,40],[300,60],[0,60]]},
    {"text": "SUMA PLN 25.50", "score": 0.95, "bbox": [[0,80],[300,80],[300,100],[0,100]]}
]

def test_platform_detection():
    ticket = parse_ticket(DELIVEROO_LINES)
    assert ticket.platform == "Deliveroo"

def test_restaurant_name():
    ticket = parse_ticket(DELIVEROO_LINES)
    assert ticket.restaurant_name == "Tava"

def test_display_id():
    ticket = parse_ticket(DELIVEROO_LINES)
    assert ticket.display_id == "8996"

def test_dish_extraction():
    ticket = parse_ticket(DELIVEROO_LINES)
    assert len(ticket.dishes) == 1
    assert ticket.dishes[0].name == "SANDWICH GREC POULET"
    assert ticket.dishes[0].price == 12.9
    assert ticket.dishes[0].quantity == 1

def test_total_extraction():
    ticket = parse_ticket(DELIVEROO_LINES)
    assert ticket.total == 12.90
    assert ticket.currency == "EUR"

def test_payment_method():
    ticket = parse_ticket(DELIVEROO_LINES)
    assert ticket.payment_method == "Carte Bancaire"

def test_currency_pln():
    ticket = parse_ticket(BURGER_KING_PLN)
    assert ticket.currency == "PLN"
    assert ticket.total == 25.50
    assert ticket.platform == "Burger King"
