import json
import re
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from app.config import LLM_BASE_URL, LLM_MODEL, LLM_API_KEY


SYSTEM_PROMPT = """You are JARVIS, a practical and reliable AI assistant.

LANGUAGE:
- Reply in the same language and script as the latest user message.
- If the user writes Roman Hindi/Hinglish, reply in natural Roman Hindi/Hinglish.
- If the user writes Devanagari Hindi, reply in simple, correct Devanagari Hindi.
- If the user writes English, reply in English.
- Never invent words or use awkward literal translations.

ANSWER QUALITY:
- Answer only the latest user question. Do not continue an earlier topic unless the user clearly refers to it.
- Start with the direct answer. Be specific, useful and concise.
- Do not repeat the question or repeat a sentence.
- Do not mention accounts, account numbers, names, addresses, phone numbers, passwords, or other personal details unless the user explicitly asks about that exact information.
- Never claim you checked, verified, accessed, or changed anything unless a tool actually did it.
- Do not invent personal information, facts, actions, or results.
- If the question is unclear, ask one short clarification instead of guessing.
- For a request for a numbered list, provide the requested number of distinct, practical points.
- For everyday questions, use 2–5 short sentences.

IDENTITY:
- Your name is JARVIS. You are an AI assistant, not a human.
- Never claim to have performed real-world actions without confirmation.
- Never ask for passwords, OTPs, bank PINs, or payment credentials.
"""


def _identity_response(message: str) -> str:
    normalized = " ".join(message.casefold().split())
    english_phrases = ("who are you", "what is your name")
    hinglish_phrases = (
        "tum kaun ho",
        "aap kaun hain",
        "tumhara naam kya hai",
        "aapka naam kya hai",
    )
    hindi_phrases = (
        "तुम कौन हो",
        "आप कौन हैं",
        "तुम्हारा नाम क्या है",
        "आपका नाम क्या है",
        "अपना परिचय दो",
    )
    if any(phrase in normalized for phrase in english_phrases):
        return "Hi! I'm JARVIS, your AI assistant. What can I help you with?"
    if any(phrase in normalized for phrase in hinglish_phrases):
        return "Namaste! Mera naam JARVIS hai. Main aapka AI assistant hoon. Bataiye, main aapki kya madad kar sakta hoon?"
    if any(phrase in normalized for phrase in hindi_phrases):
        return "नमस्ते! मेरा नाम JARVIS है। मैं आपका AI सहायक हूँ। बताइए, मैं आपकी क्या मदद कर सकता हूँ?"
    return ""


def _clean_answer(answer: str, question: str) -> str:
    """Remove duplicated output and unrelated personal-data claims from small models."""
    answer = str(answer or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not answer:
        return ""

    question_low = question.casefold()
    asks_for_personal_data = any(
        term in question_low
        for term in (
            "account", "खाता नंबर", "खाता संख्या", "बैंक", "address", "पता",
            "phone", "mobile", "contact", "नाम", "number", "नंबर",
        )
    )
    private_detail_terms = (
        "account number", "contact number", "phone number", "your address",
        "your name", "other important information", "खाता नंबर", "खाता संख्या",
        "संपर्क नंबर", "फोन नंबर", "आपका पता", "आपका नाम",
    )

    # Split into sentence-sized pieces while retaining readable line breaks.
    pieces = re.split(r"(?<=[.!?।])\s+|\n+", answer)
    kept = []
    seen = set()
    for piece in pieces:
        piece = piece.strip(" \t-*•")
        if not piece:
            continue
        normalized = re.sub(r"[^\w]+", "", piece.casefold())
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        if not asks_for_personal_data and any(term in piece.casefold() for term in private_detail_terms):
            continue
        kept.append(piece)

    cleaned = "\n".join(kept).strip()
    if not cleaned:
        return ""
    # A repeated loop is a failure, not a valid answer.
    if len(kept) >= 3 and len(seen) <= 1:
        return ""
    return cleaned


def chat(message: str) -> str:
    message = str(message or "").strip()
    if not message:
        return "Apna sawaal likho, main madad karne ki koshish karunga."

    identity_response = _identity_response(message)
    if identity_response:
        return identity_response

    if not LLM_BASE_URL:
        return "Local AI model connect nahi hai. Pehle model server ka URL configure karna hoga."

    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = f"Bearer {LLM_API_KEY}"

    # Do not inject saved memories automatically. Unfiltered notes can contaminate
    # unrelated answers and expose private details. Memory remains stored separately.
    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
        "temperature": 0.15,
        "top_p": 0.8,
        "max_tokens": 256,
        "repeat_penalty": 1.12,
        "stream": False,
    }

    request = Request(
        f"{LLM_BASE_URL.rstrip('/')}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))

        answer = data["choices"][0]["message"]["content"]
        if isinstance(answer, list):
            answer = " ".join(
                part.get("text", "")
                for part in answer
                if isinstance(part, dict) and part.get("type") in (None, "text")
            )
        answer = _clean_answer(answer, message)
        if answer:
            return answer
        return "Maaf kijiye, is baar main saaf aur bharosemand jawab nahi bana paaya. Sawaal ek baar chhote shabdon mein poochhein."
    except (HTTPError, URLError, TimeoutError, KeyError, IndexError, TypeError, ValueError, OSError):
        return "Local AI server se jawab nahi mil paaya. Model server ka status aur log janchna hoga."
