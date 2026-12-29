"""Small deterministic intent planner for JARVIS.

This is a router, not a pretend reasoning engine: it selects a narrowly
defined tool only when the user's wording is clear enough.
"""
import re


_KNOWLEDGE_PREFIXES = (
    "what is ", "what are ", "who is ", "who was ", "where is ",
    "when did ", "when was ", "why does ", "why is ", "how does ",
    "how do ", "how is ", "how are ", "explain ", "define ",
    "tell me about ", "kya hai", "kaun hai", "kaun tha", "kahan hai",
    "kab hua", "kab tha", "kyun", "kaise kaam", "kaise hota",
    "samjhao", "ke bare mein", "क्या है", "कौन है", "कौन था",
    "कहाँ है", "कहां है", "कब हुआ", "क्यों", "कैसे काम",
    "कैसे होता", "समझाओ", "के बारे में",
)


def _math_expression(message: str) -> str:
    text = str(message or "").strip().casefold()
    if not text or len(text) > 160:
        return ""

    # Explicit percentage questions: "15% of 200" / "15 percent of 200".
    percent = re.search(
        r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*(?:%|percent|प्रतिशत)\s*"
        r"(?:of|ka|की|का|के)?\s*(-?\d+(?:\.\d+)?)(?![\w.])",
        text,
    )
    if percent:
        rate, base = percent.groups()
        return f"({base}*{rate}/100)"

    # Translate common spoken arithmetic words before checking the whole expression.
    text = text.replace("×", "*").replace("÷", "/")
    text = re.sub(r"\b(?:multiplied by|times|guna)\b", "*", text)
    text = re.sub(r"\b(?:divided by|divide)\b", "/", text)
    text = re.sub(r"\b(?:plus|jod)\b", "+", text)
    text = re.sub(r"\b(?:minus|ghata)\b", "-", text)
    text = re.sub(
        r"\b(?:what is|calculate|calculator|solve|kitna hota hai|kitna hoga|"
        r"jod do|ghata do|rupees?|rupaye|rs\.?)\b",
        " ",
        text,
    )
    text = text.replace("₹", " ")
    text = text.strip(" \t?=.")
    if not re.fullmatch(r"[\d\s()+\-*/%.]+", text):
        return ""
    if not re.search(r"[+*/%]|(?<!^)-", text):
        return ""
    return text


def make_plan(message: str) -> dict:
    """Return a conservative route: calculator, knowledge, or direct chat."""
    expression = _math_expression(message)
    if expression:
        return {
            "intent": "calculation",
            "tool": "calculator",
            "expression": expression,
            "requires_confirmation": False,
        }

    lowered = " ".join(str(message or "").casefold().split())
    # Do not pretend a static local model can verify changing facts.
    live_markers = (
        "latest", "today's", "today’s", "breaking news",
        "news today", "weather today", "price today", "rate today",
        "score today", "live score", "live news", "live price",
        "live rate", "live updates", "right now", "as of today",
        "current president", "current prime minister", "current pm",
        "current cm", "current chief minister", "current weather",
        "current price", "current rate", "current news", "current status",
        "current time", "current exchange rate", "current stock price",
        "aaj ka", "aaj ki", "aaj ke", "aaj kya", "abhi ka", "abhi ki",
        "is waqt", "ताज़ा", "ताजा", "वर्तमान", "आज का", "आज की",
        "आज के", "आज क्या", "अभी का", "अभी की", "इस वक्त", "लाइव",
    )
    if any(marker in lowered for marker in live_markers):
        return {
            "intent": "current_information",
            "tool": "live_search_unavailable",
            "requires_confirmation": False,
        }

    hindi_question = any(
        marker in lowered
        for marker in ("क्या है", "क्या होता", "कौन है", "कौन था", "कहाँ है", "कहां है", "क्यों", "कैसे काम", "कैसे होता")
    )
    hinglish_question = any(
        marker in lowered
        for marker in (" kya hai", " kya hota", " kaun hai", " kaun tha", " kahan hai", " kyun", " kaise hota")
    )
    if any(lowered.startswith(prefix) for prefix in _KNOWLEDGE_PREFIXES) or hindi_question or hinglish_question:
        return {
            "intent": "general_knowledge",
            "tool": "knowledge",
            "requires_confirmation": False,
        }

    return {
        "intent": "conversation",
        "tool": "local_model",
        "requires_confirmation": False,
    }
