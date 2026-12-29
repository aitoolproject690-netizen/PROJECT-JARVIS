"""Small, privacy-gated factual retrieval for JARVIS.

Retrieves one short Wikipedia introduction for explicit general-knowledge questions.
It is optional context: the local model must still answer cautiously and cite it.
"""
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError


_PRIVATE_MARKERS = (
    "my account", "my bank", "my balance", "my phone", "my mobile",
    "my contact", "my address", "my name", "my password", "my otp",
    "my pin", "my transaction", "my customer", "my shop", "our shop",
    "mera address", "mera phone", "mera mobile", "mera naam", "meri address",
    "mera number", "meri number", "mere account", "mera balance",
    "my ledger", "my account number", "account number", "bank balance",
    "phone number", "mobile number", "contact number", "customer ledger",
    "shop ledger", "customer ka udhaar", "mere customer", "meri dukan",
    "meri dukaan", "mera bank", "mera khata", "mere paise", "meri rakam",
    "मेरा खाता", "मेरे खाते", "मेरा बैंक", "बैंक बैलेंस", "फोन नंबर",
    "मोबाइल नंबर", "संपर्क नंबर", "मेरा पता", "मेरा नाम", "मेरे पैसे",
    "मेरे ग्राहक", "ग्राहक का उधार", "दुकान का हिसाब", "दुकान का खाता",
    "पासवर्ड बताओ", "ओटीपी बताओ", "यूपीआई पिन",
)

_GENERAL_QUESTION_MARKERS = (
    "what is ", "what are ", "who is ", "who was ", "where is ", "when did ",
    "when was ", "why does ", "why is ", "how does ", "how do ", "how is ",
    "how are ", "explain ", "define ", "tell me about ",
    "kya hai", "kya hota", "kya hoti", "kya hote", "kaun hai", "kaun tha", "kahan hai", "kab hua", "kab tha",
    "kyun", "kaise kaam", "kaise hota", "samjhao", "ke bare mein",
    "क्या है", "क्या होता", "क्या होती", "क्या होते", "कौन है", "कौन था", "कहाँ है", "कहां है", "कब हुआ",
    "क्यों", "कैसे काम", "कैसे होता", "समझाओ", "के बारे में",
)


def _safe_query(question: str) -> str:
    text = str(question or "").strip()
    lowered = text.casefold()
    if len(text) < 5 or len(text) > 240:
        return ""
    if any(marker in lowered for marker in _PRIVATE_MARKERS):
        return ""
    if re.search(r"\b\d{5,}\b", text):
        return ""
    # Do not ship ordinary conversation, instructions, or personal requests
    # to a public encyclopedia. Retrieval is only for explicit factual questions.
    if not any(marker in lowered for marker in _GENERAL_QUESTION_MARKERS):
        return ""
    return text


def lookup_knowledge(question: str) -> str:
    """Return one attributed encyclopedia extract; empty string on any failure."""
    query = _safe_query(question)
    if not query:
        return ""
    lang = "hi" if re.search(r"[\u0900-\u097f]", query) else "en"
    api = f"https://{lang}.wikipedia.org/w/api.php"
    params = urlencode({
        "action": "query", "list": "search", "srsearch": query,
        "format": "json", "utf8": "1", "srlimit": "1",
    })
    request = Request(
        f"{api}?{params}",
        headers={"User-Agent": "JARVIS-AndroidAssistant/1.0 (knowledge lookup)"},
    )
    try:
        with urlopen(request, timeout=4) as response:
            results = json.loads(response.read().decode("utf-8"))
        hits = results.get("query", {}).get("search", [])
        if not hits:
            return ""
        title = str(hits[0].get("title", "")).strip()
        if not title:
            return ""
        detail_params = urlencode({
            "action": "query", "prop": "extracts", "exintro": "1",
            "explaintext": "1", "redirects": "1", "titles": title,
            "format": "json", "utf8": "1",
        })
        detail_req = Request(
            f"{api}?{detail_params}",
            headers={"User-Agent": "JARVIS-AndroidAssistant/1.0 (knowledge lookup)"},
        )
        with urlopen(detail_req, timeout=4) as response:
            detail = json.loads(response.read().decode("utf-8"))
        pages = detail.get("query", {}).get("pages", {})
        page = next(iter(pages.values()), {})
        extract = re.sub(r"\s+", " ", str(page.get("extract", ""))).strip()
        if not extract:
            return ""
        page_title = str(page.get("title", title))
        url_title = page_title.replace(" ", "_")
        return (
            f"Source: Wikipedia ({lang}), {page_title}\n"
            f"URL: https://{lang}.wikipedia.org/wiki/{url_title}\n"
            f"Facts: {extract[:1600]}"
        )
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, KeyError):
        return ""
