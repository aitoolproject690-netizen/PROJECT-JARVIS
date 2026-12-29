"""Conservative intent routing for JARVIS.

The planner chooses deterministic tools only when the user's wording is clear.
"""
import re


_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_KNOWLEDGE_PREFIXES = (
    "what is ", "what are ", "who is ", "who was ", "where is ",
    "when did ", "when was ", "why does ", "why is ", "how does ",
    "how do ", "how is ", "how are ", "explain ", "define ",
    "tell me about ", "kya hai", "kya hota", "kya hoti", "kya hote",
    "kaun hai", "kaun tha", "kahan hai", "kab hua", "kab tha",
    "kyun", "kaise kaam", "kaise hota", "samjhao", "ke bare mein",
    "क्या है", "क्या होता", "क्या होती", "क्या होते", "कौन है",
    "कौन था", "कहाँ है", "कहां है", "कब हुआ", "क्यों",
    "कैसे काम", "कैसे होता", "समझाओ", "के बारे में",
)

_PERSONAL_MARKERS = (
    "my ", "our ", "me ", "mera ", "meri ", "mere ", "hamara ",
    "hamari ", "apna ", "apni ", "aapka ", "aapki ", "tumhara ",
    "tumhari ", "meri dukan", "meri dukaan", "hamari dukan",
    "hamari dukaan", "my shop", "our shop", "मेरी ", "मेरा ",
    "मेरे ", "अपना ", "अपनी ", "आपका ", "आपकी ", "तुम्हारा ",
    "तुम्हारी ", "दुकान में", "मेरी दुकान", "हमारी दुकान",
)

_MATH_HINT = re.compile(
    r"(?<!\w)(?:guna|gune|gunaa|times|multiplied by|divide|divided by|"
    r"plus|minus|jod|ghata|गुना|गुणा|गुने|गुणे|बार|जोड़|जोड|घटा)(?!\w)"
)


def _math_expression(message: str) -> str:
    text = str(message or "").strip().casefold().translate(_DEVANAGARI_DIGITS)
    if not text or len(text) > 180:
        return ""

    number = r"(-?\d+(?:\.\d+)?)"
    multiplication_words = r"(?:guna|gune|gunaa|गुना|गुणा|गुने|गुणे|times|बार)"

    # Natural Hindi/Hinglish forms: "15 ka 4 guna", "15 का 4 गुना",
    # "15 guna 4", "15 गुना 4", and "15 ko 4 se guna".
    patterns = (
        rf"(?<!\w){number}\s+(?:ka|ki|ke|का|की|के)\s+{number}\s+{multiplication_words}(?!\w)",
        rf"(?<!\w){number}\s*{multiplication_words}\s*{number}(?![\w.])",
        rf"(?<!\w){number}\s+(?:ko|को)\s+{number}\s+(?:se|से)\s+{multiplication_words}(?!\w)",
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return f"({match.group(1)}*{match.group(2)})"

    # Explicit percentage questions: "15% of 200", "15 percent of 200",
    # and "200 ka 15 pratishat".
    percent = re.search(
        rf"(?<![\w.]){number}\s*(?:%|percent|प्रतिशत)\s*(?:of|ka|की|का|के)?\s*{number}(?![\w.])",
        text,
    )
    if percent:
        rate, base = percent.groups()
        return f"({base}*{rate}/100)"

    reverse_percent = re.search(
        rf"(?<![\w.]){number}\s+(?:ka|की|का|के)\s+{number}\s*(?:percent|प्रतिशत)(?!\w)",
        text,
    )
    if reverse_percent:
        base, rate = reverse_percent.groups()
        return f"({base}*{rate}/100)"

    text = text.replace("×", "*").replace("÷", "/")
    text = re.sub(r"(?<!\w)(?:multiplied by|times|guna|gune|gunaa|गुना|गुणा|गुने|गुणे|बार)(?!\w)", "*", text)
    text = re.sub(r"(?<!\w)(?:divided by|divide|भाग)(?!\w)", "/", text)
    text = re.sub(r"(?<!\w)(?:plus|jod|जोड़|जोड)(?!\w)", "+", text)
    text = re.sub(r"(?<!\w)(?:minus|ghata|घटा)(?!\w)", "-", text)
    text = re.sub(r"(?<!\w)(?:ka|ki|ke|का|की|के)(?!\w)", " ", text)
    text = re.sub(
        r"(?<!\w)(?:what is|calculate|calculator|solve|kitna hota hai|kitna hoga|"
        r"kitna|hota hai|hoga|karo|please|कितना होता है|कितना होगा|कितना|"
        r"होता है|होगा|करो|बताओ|निकालो)(?!\w)",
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


def _is_personal_question(text: str) -> bool:
    return any(marker in text for marker in _PERSONAL_MARKERS)


def _is_shop_customer_low(text: str) -> bool:
    """Recognize common low-customer/low-sales questions without relying on the LLM."""
    customer_markers = ("grahak", "grahakon", "customer", "customers", "ग्राहक", "ग्राहकों")
    if not any(marker in text for marker in customer_markers):
        return False
    low_markers = ("kam", "कम", "low", "slow", "ghat", "घट", "down")
    if any(marker in text for marker in low_markers):
        return True
    # Speech recognition sometimes writes "kaam" for "kam" in a shop sentence.
    shop_markers = ("dukaan", "dukan", "shop", "store", "दुकान")
    return "kaam" in text and any(marker in text for marker in shop_markers)


def _is_shop_feeling(message: str) -> bool:
    """Recognize a user expressing disappointment or low mood about their shop."""
    shop_markers = ("dukaan", "dukan", "shop", "store", "दुकान")
    feeling_markers = (
        "acha nahi", "achha nahi", "accha nahi", "man nahi laga",
        "mann nahi laga", "mood kharab", "bura laga", "pareshan",
        "dukhi", "udaas", "felt bad", "not happy", "not good",
        "sad", "upset", "disappointed", "rough day", "bad day",
        "feeling low", "mood was off", "अच्छा नहीं लगा", "मन नहीं लगा",
        "मूड खराब", "बुरा लगा", "परेशान", "उदास",
    )
    return (
        any(marker in message for marker in shop_markers)
        and any(marker in message for marker in feeling_markers)
    )


def _is_general_emotional_distress(message: str) -> bool:
    """Recognize first-person distress across English, Hinglish, and Hindi.

    Shop-specific feelings are routed before this function, so this route never
    assumes that a general low mood is caused by work or the user's shop.
    """
    distress_markers = (
        "pareshan", "pareshani", "tension", "stress", "stressed",
        "overwhelmed", "dukhi", "udaas", "udas", "ghabra", "ghabrahat",
        "sad", "upset", "anxious", "anxiety", "worried", "worrying",
        "lonely", "alone", "empty", "hopeless", "down", "depressed",
        "depression", "scared", "afraid", "exhausted", "burnt out",
        "burned out", "not okay", "not ok", "not good",
        "don't feel okay", "do not feel okay", "don't feel ok",
        "do not feel ok", "not feeling okay", "not feeling ok",
        "feeling low", "feel low", "mann kharab", "man kharab", "mann nahi lag",
        "man nahi lag", "mood off", "mood kharab", "dil udaas",
        "dil nahi lag", "rona aa", "akela lag", "thak gaya", "thak gayi",
        "परेशान", "परेशानी", "तनाव", "टेंशन", "दुखी", "उदास", "घबर",
        "बेचैन", "चिंता", "मन खराब", "मूड खराब", "मन नहीं लग",
        "दिल उदास", "दिल नहीं लग", "अकेला लग", "अकेली लग",
        "रोने का मन", "थक गया", "थक गई", "अकेलापन", "डर लग",
        "अच्छा नहीं लग रहा", "अच्छा नहीं लग रहा है",
    )
    personal_state_markers = (
        "main ", "mai ", "mujhe ", "mera ", "meri ", "man ", "mann ",
        "mood ", "i feel", "i am ", "i'm ", "i have ", "i've ",
        "ive been feeling", "i've been feeling", "i don't feel",
        "i do not feel", "my mood", "my mind", "feeling ",
        "मैं ", "मुझे ", "मेरा ", "मेरी ", "मन ", "मेरा मन", "मेरा मूड",
        "आज मैं", "आज मुझे",
    )
    has_distress = any(marker in message for marker in distress_markers)
    has_personal_state = any(marker in message for marker in personal_state_markers)
    return has_distress and has_personal_state


def _is_general_knowledge_question(text: str) -> bool:
    if _is_personal_question(text):
        return False
    if any(text.startswith(prefix) for prefix in _KNOWLEDGE_PREFIXES):
        return True
    suffixes = (
        " kya hai", " kya hota hai", " kya hoti hai", " kya hote hain",
        " kaun hai", " kaun tha", " kahan hai", " kab hua", " kyun",
        " क्या है", " क्या होता है", " क्या होती है", " क्या होते हैं",
        " कौन है", " कौन था", " कहाँ है", " कहां है", " कब हुआ", " क्यों",
    )
    return any(text.rstrip(" ?!.।").endswith(suffix.rstrip()) for suffix in suffixes)


def make_plan(message: str) -> dict:
    """Return a conservative route for calculation, knowledge, live data, or chat."""
    raw = str(message or "").strip()
    lowered = " ".join(raw.casefold().split())
    normalized_digits = lowered.translate(_DEVANAGARI_DIGITS)

    expression = _math_expression(raw)
    if expression:
        return {
            "intent": "calculation",
            "tool": "calculator",
            "expression": expression,
            "requires_confirmation": False,
        }

    # A garbled spoken arithmetic request must not be handed to a tiny model
    # that may invent a result or attach nonsensical units.
    if _MATH_HINT.search(normalized_digits) and re.search(r"\d", normalized_digits):
        return {
            "intent": "calculation_needs_clarification",
            "tool": "calculation_unrecognized",
            "requires_confirmation": False,
        }

    if _is_shop_feeling(normalized_digits):
        return {
            "intent": "shop_emotional_support",
            "tool": "shop_feeling",
            "requires_confirmation": False,
        }

    if _is_general_emotional_distress(normalized_digits):
        return {
            "intent": "general_emotional_support",
            "tool": "general_feeling",
            "requires_confirmation": False,
        }

    if _is_shop_customer_low(normalized_digits):
        return {
            "intent": "shop_customer_flow",
            "tool": "shop_advice",
            "requires_confirmation": False,
        }

    live_markers = (
        "latest", "today's", "today’s", "breaking news", "news today",
        "weather today", "price today", "rate today", "score today",
        "live score", "live news", "live price", "live rate", "live updates",
        "right now", "as of today", "current president", "current prime minister",
        "current pm", "current cm", "current chief minister", "current weather",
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

    if _is_general_knowledge_question(lowered):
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
