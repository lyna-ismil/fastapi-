"""ticket_parser.py — Generic & Tunisian Receipt Parser."""

import re
from typing import List, Optional
from .schemas import TicketInfo, DishItem

# ── Global Patterns ───────────────────────────────────────────

# Matches prices like: 12.500, 12,500, 12.50, 1500 (millimes)
# In Tunisia, 3 decimals is standard (1.500 = 1 DT 500 millimes)
# We look for a number with 2-3 decimals, optionally followed by currency symbol.
PRICE_RE = re.compile(r"(?:\b[A-Z]{2,3}\s*)?(\d+[.,]\d{2,3})(?:\s*[€$£DdTt]|Millimes)?")

# ── Keywords ──────────────────────────────────────────────────
PLATFORM_KEYWORDS = {
    "Keytchens": r"(?i)keytchens",
    "Deliveroo": r"(?i)deliveroo",
    "Uber Eats": r"(?i)uber\s*eats",
    "Glovo":     r"(?i)glovo",
    "Monoprix":  r"(?i)monoprix",
    "Carrefour": r"(?i)carrefour",
    "Aziza":     r"(?i)aziza",
    "Mg":        r"(?i)\bmg\b|magasin\s*g[ée]n[ée]ral",
}

TOTAL_KEYWORDS = r"(?i)(total|totale|net\s*[àa]\s*payer|montant|somme|payé|amount)"

# ── Helper Functions ──────────────────────────────────────────

def _parse_price(price_str: str) -> float:
    """
    Convert a price string to float.
    Handles Tunisian '1.500' vs European '1,50'.
    """
    clean = price_str.replace(",", ".").replace(" ", "")
    try:
        val = float(clean)
        return val
    except ValueError:
        return 0.0

def _detect_platform(text: str) -> str | None:
    for name, pattern in PLATFORM_KEYWORDS.items():
        if re.search(pattern, text):
            return name
    return None

def _extract_date(text: str, filename_or_url: str = "") -> str | None:
    """Extract date from text, fallback to filename/URL."""
    # 1. OCR Text: Common formats DD/MM/YYYY
    match_ocr = re.search(r"(\d{2}[/-]\d{2}[/-]\d{4})", text)
    if match_ocr:
        return match_ocr.group(1).replace("-", "/")
    
    # 2. OCR Text / URL Fallback: ISO Format YYYY-MM-DD
    # Often found in Keytchens URLs: ...orders/summary_2026-02-06.jpg
    # Or filenames: receipt_2026-02-06.jpg
    
    # Search in text first
    match_iso_text = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if match_iso_text:
        return match_iso_text.group(1)

    # Search in filename/URL if provided
    if filename_or_url:
        match_iso_url = re.search(r"(\d{4}-\d{2}-\d{2})", filename_or_url)
        if match_iso_url:
            return match_iso_url.group(1)
            
    return None

def parse_ticket(lines: List[dict], filename_or_url: str = "") -> TicketInfo:
    """
    Parse OCR lines into structured data with Tunisian context support.
    
    Args:
        lines: List of OCR dicts {'text': '...', 'bbox': ...}
        filename_or_url: Source string to extract date fallback.
    """
    full_text = "\n".join(l["text"] for l in lines)
    texts = [l["text"] for l in lines]
    
    # 1. Platform & Name Detection
    platform = _detect_platform(full_text)
    restaurant_name = None
    
    # If platform known, use it as name (unless it's a courier like Deliveroo)
    if platform and platform not in ["Deliveroo", "Uber Eats"]:
        restaurant_name = platform
    elif not restaurant_name:
        # Fallback: Use first valid text line as merchant name
        for line in lines[:3]:
            t = line["text"].strip()
            # Name validation: >3 chars, no numbers
            if len(t) > 3 and not re.search(r"\d", t):
                restaurant_name = t
                break
    
    # 2. Date Extraction (OCR -> URL Fallback)
    order_date = _extract_date(full_text, filename_or_url)
    
    # 3. Currency Detection (Context-aware)
    currency = "EUR" # Default
    # Check for TND specific symbols or 3-decimal context
    if re.search(r"(?i)(TND|DT|Dinar|Millimes)", full_text):
        currency = "TND"
    elif "€" in full_text:
        currency = "EUR"
    elif "$" in full_text:
        currency = "USD"
    # If explicit 3-decimal prices are found and no other currency symbol, imply TND
    elif re.search(r"\d+\.\d{3}\b", full_text):
         currency = "TND"

    # 4. Item & Total Extraction
    dishes = []
    total_val = None
    total_index = len(lines) # Stop parsing items at Total line
    
    # Locate Total first
    for i, line in enumerate(lines):
        if re.search(TOTAL_KEYWORDS, line["text"]):
            prices = re.findall(PRICE_RE, line["text"])
            if prices:
                total_val = _parse_price(prices[-1])
                total_index = i
                break
            # Check next line for dangling total value
            elif i + 1 < len(lines):
                prices_next = re.findall(PRICE_RE, lines[i+1]["text"])
                if prices_next:
                    total_val = _parse_price(prices_next[0])
                    total_index = i + 1
                    break
    
    # Parse Items (Reverse order or Top-down? Top-down is standard)
    for i in range(total_index):
        line = lines[i]
        t = line["text"].strip()
        
        # Skip noise / platform headers
        if len(t) < 3 or _detect_platform(t):
            continue
        
        # Generic Item Pattern: "Text <spaces> Price"
        # Adjusted to be more lenient on spaces
        # Group 1: Item Name (Greedy)
        # Group 2: Price (At end of string)
        match = re.search(r"^(.+?)\s+(\d+[.,]\d{2,3})$", t)
        
        if match:
            # Check if line seems to be valid item info
            name_raw = match.group(1).strip()
            price = _parse_price(match.group(2))
            
            # Additional heuristic: Price shouldn't be too huge (unless it's Millimes?)
            # In TND, 1.500 is 1.5. If inputs are 1500 without dot, it's ambiguous.
            # Assuming inputs always have dot/comma for decimals as per regex.
            
            if price > 0 and len(name_raw) > 2:
                # Check for explicit quantity "2x ..."
                qty = 1
                qty_match = re.search(r"^(\d+)\s*[xX]\s+(.+)", name_raw)
                if qty_match:
                    qty = int(qty_match.group(1))
                    name = qty_match.group(2).strip()
                else:
                    name = name_raw
                
                dishes.append(DishItem(name=name, quantity=qty, price=price))

    return TicketInfo(
        restaurant_name=restaurant_name,
        platform=platform,
        order_date=order_date,
        total=total_val,
        currency=currency,
        dishes=dishes,
        raw_text=full_text
    )
