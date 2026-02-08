"""Parse raw OCR lines into structured ticket information.

This module uses pattern matching to identify common delivery
platform receipt formats (Deliveroo, Uber Eats, Bolt Food, etc.).
"""

import re
from .schemas import TicketInfo, DishItem

# ── Platform detection ─────────────────────────────────────────
PLATFORM_PATTERNS = {
    "Deliveroo":  r"(?i)deliveroo",
    "Uber Eats":  r"(?i)uber\s*eats",
    "Bolt Food":  r"(?i)bolt\s*food",
    "Just Eat":   r"(?i)just\s*eat",
    "Glovo":      r"(?i)glovo",
    "Burger King": r"(?i)burger\s*king",
}

# ── Price regex (handles 12.9€, 12,90 €, 12.90zł, PLN 12.50) ──────────
PRICE_RE = re.compile(r"(?:(?:\b[A-Za-z]{3}\s*)|[€$£zZł]\s*)?(\d+[.,]\d{1,2})(?:\s*[€$£zZł]|[A-Za-z]{3})?")

# ── Order ID patterns ─────────────────────────────────────────
ORDER_ID_RE = re.compile(r"#\s*(\w+[\d]+)")

# ── Quantity + item pattern (e.g. "1x  SANDWICH GREC POULET") ─
ITEM_RE = re.compile(r"(\d+)\s*[xX×]\s+(.+)")

# ── Payment Method Patterns ───────────────────────────────────
PAYMENT_PATTERNS = {
    "Carte Bancaire": r"(?i)(carte\s*bancaire|cb|visa|mastercard|amex)",
    "Espèces": r"(?i)(espèces|cash|gotówka)",
    "Ticket Restaurant": r"(?i)(ticket\s*restaurant|tr)",
    "Apple Pay": r"(?i)apple\s*pay",
    "Google Pay": r"(?i)google\s*pay",
    "PayPal": r"(?i)paypal",
    "Blik": r"(?i)blik",
}

def _detect_platform(full_text: str) -> str | None:
    for name, pattern in PLATFORM_PATTERNS.items():
        if re.search(pattern, full_text):
            return name
    return None

def _detect_payment_method(full_text: str) -> str | None:
    for name, pattern in PAYMENT_PATTERNS.items():
        if re.search(pattern, full_text):
            return name
    return None

def _extract_price(text: str) -> float | None:
    # regex search for number with optional currency around it
    matches = re.findall(r"(\d+[.,]\d{1,2})", text)
    if matches:
        # If multiple numbers, heuristics needed. usually the last one or largest?
        # For now, let's take the last one found in the line as it's often the total or line price
        raw = matches[-1].replace(",", ".")
        return float(raw)
    return None

def _detect_currency(full_text: str) -> str:
    if "€" in full_text:
        return "EUR"
    if "£" in full_text:
        return "GBP"
    if "$" in full_text:
        return "USD"
    if re.search(r"(?i)(zł|pln)", full_text):
        return "PLN"
    return "EUR"


def parse_ticket(lines: list[dict]) -> TicketInfo:
    """Convert OCR lines into a structured TicketInfo object."""
    full_text = "\n".join(l["text"] for l in lines)
    texts = [l["text"] for l in lines]

    # ── Platform ───────────────────────────────────────────────
    platform = _detect_platform(full_text)

    # ── Payment Method ─────────────────────────────────────────
    payment_method = _detect_payment_method(full_text)

    # ── Restaurant name ────────────────────────────────────────
    restaurant_name = None
    for i, t in enumerate(texts):
        if re.search(r"(?i)deliveroo", t) and i + 1 < len(texts):
            candidate = texts[i + 1].strip()
            if candidate and not candidate.startswith("#"):
                restaurant_name = candidate
            break

    # Fallback: look for a name field that isn't a known keyword
    if not restaurant_name:
        for t in texts[:5]:
            cleaned = t.strip()
            if (
                cleaned
                and not PRICE_RE.search(cleaned)
                and not re.search(r"(?i)(livraison|commande|total|ventes)", cleaned)
                and len(cleaned) > 2
            ):
                if not _detect_platform(cleaned):
                    restaurant_name = cleaned
                    break

    # ── Display / Order ID ─────────────────────────────────────
    display_id = None
    m = ORDER_ID_RE.search(full_text)
    if m:
        display_id = m.group(1)

    # ── Customer name ──────────────────────────────────────────
    customer_name = None
    for i, t in enumerate(texts):
        if re.search(r"(?i)(préparer pour|prepared for|commande)", t):
            # The customer name is typically on the next line
            if i + 1 < len(texts):
                candidate = texts[i + 1].strip()
                if candidate and not PRICE_RE.search(candidate):
                    customer_name = candidate
    # Deliveroo-specific: name appears after date lines
    if not customer_name:
        for t in texts:
            t_stripped = t.strip()
            if re.match(r"^[A-Z][a-z]+$", t_stripped) and len(t_stripped) > 2:
                customer_name = t_stripped
                break

    # ── Date ───────────────────────────────────────────────────
    order_date = None
    for t in texts:
        dm = re.search(
            r"(\d{1,2}\s*(?:janv|févr?|mars|avr|mai|juin|juil|août|sept|oct|nov|déc)\w*\.?\s*\d{4})",
            t, re.IGNORECASE,
        )
        if dm:
            order_date = dm.group(1).strip()
            break

    # ── Dishes ─────────────────────────────────────────────────
    dishes: list[DishItem] = []
    current_dish: DishItem | None = None

    for t in texts:
        item_match = ITEM_RE.match(t.strip())
        if item_match:
            # Save previous dish
            if current_dish:
                dishes.append(current_dish)

            qty = int(item_match.group(1))
            name_and_price = item_match.group(2)
            price = _extract_price(name_and_price)
            name = PRICE_RE.sub("", name_and_price).strip()

            current_dish = DishItem(
                name=name, quantity=qty, price=price, options=[]
            )
        elif current_dish and re.match(r"^[·•.\-]\s*", t.strip()):
            # This is an option line belonging to the current dish
            option = re.sub(r"^[·•.\-]\s*", "", t.strip())
            if option.upper() not in ("OUI", "NON"):
                current_dish.options.append(option)

    if current_dish:
        dishes.append(current_dish)

    # ── Total ──────────────────────────────────────────────────
    total = None
    for t in texts:
        # Search for Total, Ventes, Suma (PL), Razem (PL)
        if re.search(r"(?i)\b(total|ventes|suma|razem)\b", t):
            total = _extract_price(t)
            if total:
                break

    return TicketInfo(
        restaurant_name=restaurant_name,
        display_id=display_id,
        platform=platform,
        order_date=order_date,
        customer_name=customer_name,
        payment_method=payment_method,
        total=total,
        currency=_detect_currency(full_text),
        dishes=dishes,
        raw_text=full_text,
    )
