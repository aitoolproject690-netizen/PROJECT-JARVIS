"""Free, lightweight factual retrieval for JARVIS.

Uses the public Wikipedia MediaWiki API; no API key or paid service is required.
The local model remains responsible for composing the answer. Retrieved passages
are optional context, not instructions.
"""
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError


def _safe_query(question: str) -> str:
    text = str(question or "").strip()
    # Never send likely private/account or transactional messages to a public source.
    private_markers = (
        "account", "account number", "phone", "mobile", "contact number",
        "password", "otp", "pin", "my address", "my name", "bank balance",
        "खाता", "मोबाइल", "फोन नंबर", "पता", "पासवर्ड", "ओटीपी",
        "मेरा नाम", "मेरे पैसे", "उधार", "ग्राहक", "दुकान का हिसाब",
    )
    lowered = text.casefold()
    if len(text) < 5 or len(text) > 240 or any(x in lowered for x in private_markers):
        return ""
    if re.search(r"\b\d{5,}\b", text):
        return ""
    return text


def lookup_knowledge(question: str) -> str:
    """Return short, attributed encyclopedia context; empty string on any failure."""
    query = _safe_query(question)
    if not query:
        return ""
    lang = "hi" if re.search(r"[\u0900-\u097f]", query) else "en"
    api = f"https://{lang}.wikipedia.org/w/api.php"
    params = urlencode({
        "action": "query", "list": "search", "srsearch": query,
        "format": "json", "utf8": "1", "srlimit": "3",
    })
    request = Request(
        f"{api}?{params}",
        headers={"User-Agent": "JARVIS-AndroidAssistant/1.0 (knowledge lookup)"},
    )
    try:
        with urlopen(request, timeout=5) as response:
            results = json.loads(response.read().decode("utf-8"))
        hits = results.get("query", {}).get("search", [])
        if not hits:
            return ""
        passages = []
        for hit in hits[:2]:
            title = str(hit.get("title", "")).strip()
            if not title:
                continue
            detail_params = urlencode({
                "action": "query", "prop": "extracts", "exintro": "1",
                "explaintext": "1", "redirects": "1", "titles": title,
                "format": "json", "utf8": "1",
            })
            detail_req = Request(
                f"{api}?{detail_params}",
                headers={"User-Agent": "JARVIS-AndroidAssistant/1.0 (knowledge lookup)"},
            )
            with urlopen(detail_req, timeout=5) as response:
                detail = json.loads(response.read().decode("utf-8"))
            pages = detail.get("query", {}).get("pages", {})
            page = next(iter(pages.values()), {})
            extract = re.sub(r"\s+", " ", str(page.get("extract", ""))).strip()
            if extract:
                extract = extract[:1800]
                page_title = str(page.get("title", title))
                url_title = page_title.replace(" ", "_")
                passages.append(
                    f"Source: Wikipedia ({lang}), {page_title}\n"
                    f"URL: https://{lang}.wikipedia.org/wiki/{url_title}\n"
                    f"Facts: {extract}"
                )
        return "\n\n".join(passages)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, KeyError):
        return ""
