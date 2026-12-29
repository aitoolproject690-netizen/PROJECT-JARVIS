import re
from decimal import Decimal, InvalidOperation

def parse_command(text: str):
    """Conservative Hindi/Hinglish command preview. Never writes to the ledger."""
    raw = text.strip()
    low = raw.lower()
    if not raw:
        return {"intent": "unknown", "message": "Baat samajh nahi aayi. Dobara bolo."}

    # Query examples: "Narayan ka hisaab dikhao", "Narayan ka khata kholo"
    query_match = re.search(r"(.+?)\s+(?:ka|ki)\s+(?:hisaab|khata)\s+(?:dikhao|batao|kholo)", low)
    if query_match:
        return {"intent": "show_ledger", "customer_name": query_match.group(1).strip().title(),
                "message": "Customer ka ledger kholne ke liye naam verify karo."}

    # Mutation examples: "Narayan ke naam 200 rupaye udhaar likho"
    amount_match = re.search(r"(?:₹\s*)?(\d+(?:\.\d{1,2})?)\s*(?:rupaye|rupees|rs\.?|₹)", low)
    name_match = re.search(r"(.+?)\s+(?:ke naam|ke khate|ke khata)\s+", low)
    if amount_match and name_match and any(k in low for k in ("udhaar", "baki", "baaki", "jama", "wapas", "jamaa")):
        try:
            amount = Decimal(amount_match.group(1))
        except InvalidOperation:
            amount = Decimal("0")
        if amount <= 0:
            return {"intent": "unknown", "message": "Rakam samajh nahi aayi."}
        is_payment = any(k in low for k in ("jama", "jamaa", "wapas", "bhar diye", "de diye"))
        return {
            "intent": "ledger_preview",
            "customer_name": name_match.group(1).strip().title(),
            "amount_rupees": str(amount),
            "entry_type": "payment" if is_payment else "credit",
            "requires_confirmation": True,
            "message": "Ye sirf preview hai. Confirm kiye bina khate mein kuch nahi likha jayega."
        }
    if low.strip(" .,!?।") in {"namaste", "hello", "hi", "hey", "hi jarvis", "hello jarvis", "namaste jarvis", "jarvis"}:
        return {"intent": "chat", "message": "Haan bhai, bolo. Main sun raha hoon."}
    return {"intent": "unknown", "message": "Is command ko abhi pakka samajh nahi paaya. Koi badlav nahi kiya."}
