"""Gemini-powered conversation and safe Android action planning.

The model can propose only the allow-listed actions declared below. Android performs
those actions locally after validating parameters; Gemini never receives device access.
"""
import json
import re
from collections import deque
from threading import RLock
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import GEMINI_API_KEY, GEMINI_MODEL

_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_HISTORY = deque(maxlen=8)
_LOCK = RLock()

_SYSTEM_PROMPT = """You are JARVIS, a practical Android voice assistant for the user's own phone.
Reply in the same language and script as the latest user message: Roman Hindi/Hinglish stays Roman Hindi; Devanagari stays Hindi; English stays English.
Understand short, imperfect speech naturally. Be concise and friendly. Use conversation context for clear follow-ups.
You may request ONLY the Android actions declared as tools. You do not execute them yourself.
Call a tool only when the user clearly asked for that action. Never open an app just because it was mentioned in ordinary conversation.
For YouTube, search/play requests should call play_youtube with the requested query.
For a WhatsApp message, require both a clear recipient/contact name and the exact message text. If either is missing, ask one short question; do not invent message text.
For an Instagram DM, require the exact username and message text. Do not guess a username from a person's display name.
For a phone call, require a contact name or phone number. The app opens the phone dialer for the user to review and place the call.
For WhatsApp, the app opens a chat with the message prefilled; the user must review and tap Send. For Instagram, the app opens the DM and copies the text; the user must paste and send. Never claim a message was sent.
Never claim a call was placed or an app action completed before the Android app reports the result.
Do not request passwords, OTPs, UPI PINs, or banking credentials.
When the user asks a normal question or just wants to chat, answer directly without calling an action.
"""

_FUNCTIONS = [
    {
        "name": "open_app",
        "description": "Open one of the user's installed apps. Use only when the user clearly asks to open that app.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "app": {
                    "type": "STRING",
                    "enum": ["youtube", "whatsapp", "instagram", "phone"],
                    "description": "The app to open."
                }
            },
            "required": ["app"]
        }
    },
    {
        "name": "play_youtube",
        "description": "Search YouTube for a song, video, channel, or topic requested by the user and open the results.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING", "description": "The exact search query."}
            },
            "required": ["query"]
        }
    },
    {
        "name": "send_whatsapp_message",
        "description": "Open a WhatsApp chat with a device contact and prepare a message. The user reviews and taps Send.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "contact_name": {"type": "STRING", "description": "Exact or commonly used contact name stored on the phone."},
                "message": {"type": "STRING", "description": "The message dictated by the user."}
            },
            "required": ["contact_name", "message"]
        }
    },
    {
        "name": "send_instagram_message",
        "description": "Open an Instagram DM conversation using the recipient's exact Instagram username. The user pastes the copied message and sends it.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "username": {"type": "STRING", "description": "Exact Instagram username without @."},
                "message": {"type": "STRING", "description": "The message dictated by the user."}
            },
            "required": ["username", "message"]
        }
    },
    {
        "name": "place_call",
        "description": "Open the phone dialer for a contact or phone number. The user reviews and places the call.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "contact_name_or_number": {"type": "STRING", "description": "A contact name stored in the phone or a phone number."}
            },
            "required": ["contact_name_or_number"]
        }
    }
]

_ALLOWED = {
    "open_app": {"app"},
    "play_youtube": {"query"},
    "send_whatsapp_message": {"contact_name", "message"},
    "send_instagram_message": {"username", "message"},
    "place_call": {"contact_name_or_number"},
}


def clear_history():
    with _LOCK:
        _HISTORY.clear()


def _validate_action(name, arguments):
    if name not in _ALLOWED or not isinstance(arguments, dict):
        return None
    allowed = _ALLOWED[name]
    values = {}
    for key in allowed:
        value = arguments.get(key)
        if not isinstance(value, str):
            return None
        value = value.strip()
        if not value or len(value) > (1200 if key == "message" else 160):
            return None
        values[key] = value

    if name == "open_app":
        values["app"] = values["app"].casefold()
        if values["app"] not in {"youtube", "whatsapp", "instagram", "phone"}:
            return None
    elif name == "play_youtube":
        values["query"] = values["query"][:180]
    elif name == "send_instagram_message":
        values["username"] = values["username"].lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", values["username"]):
            return None
        values["message"] = values["message"][:1200]
    elif name == "send_whatsapp_message":
        values["message"] = values["message"][:1200]
    return values


def _parse_response(payload):
    """Return either a validated tool request or a plain model reply."""
    candidates = payload.get("candidates") or []
    if not candidates:
        return {"kind": "text", "text": ""}
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text_parts = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        call = part.get("functionCall")
        if isinstance(call, dict):
            name = str(call.get("name") or "")
            args = _validate_action(name, call.get("args"))
            if args is not None:
                return {"kind": "action", "action": name, "arguments": args}
        text = part.get("text")
        if isinstance(text, str) and text.strip():
            text_parts.append(text.strip())
    return {"kind": "text", "text": "\n".join(text_parts).strip()}


def _language(message):
    if re.search(r"[\u0900-\u097f]", message):
        return "hi"
    lowered = message.casefold()
    if any(token in lowered.split() for token in ("hai", "ho", "hain", "nahi", "mujhe", "mera", "meri", "ko", "batao", "chala", "bhej")):
        return "hinglish"
    return "en"


def _action_ack(action, message):
    language = _language(message)
    if language == "hi":
        return {
            "open_app": "ऐप खोल रहा हूँ।",
            "play_youtube": "YouTube पर खोज रहा हूँ।",
            "send_whatsapp_message": "WhatsApp पर संदेश तैयार कर रहा हूँ। भेजने से पहले जाँच लेना।",
            "send_instagram_message": "Instagram चैट खोल रहा हूँ और संदेश कॉपी कर रहा हूँ। वहाँ पेस्ट करके भेज देना।",
            "place_call": "फोन डायलर खोल रहा हूँ। नंबर देखकर कॉल लगा लेना।",
        }[action]
    if language == "en":
        return {
            "open_app": "Opening the app.",
            "play_youtube": "Searching YouTube.",
            "send_whatsapp_message": "Preparing the WhatsApp message. Review it and tap Send.",
            "send_instagram_message": "Opening the Instagram chat and copying your message. Paste it there and send.",
            "place_call": "Opening the phone dialer. Review the number and place the call.",
        }[action]
    return {
        "open_app": "App khol raha hoon.",
        "play_youtube": "YouTube par search kar raha hoon.",
        "send_whatsapp_message": "WhatsApp message taiyar kar raha hoon. Ek baar dekhkar Send dabana.",
        "send_instagram_message": "Instagram chat khol raha hoon aur message copy kar raha hoon. Wahan paste karke bhej dena.",
        "place_call": "Phone dialer khol raha hoon. Number dekhkar call laga lena.",
    }[action]


def interpret_command(message):
    """Ask Gemini to chat or request one allow-listed device action.

    Returns None when no Gemini key is configured, allowing the local assistant
    to keep working unchanged.
    """
    if not GEMINI_API_KEY:
        return None
    message = str(message or "").strip()
    if not message:
        return {"intent": "chat", "message": "Bolo bhai, kya karna hai?"}

    with _LOCK:
        history = list(_HISTORY)
    contents = history + [{"role": "user", "parts": [{"text": message[:2000]}]}]
    payload = {
        "systemInstruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
        "contents": contents,
        "tools": [{"functionDeclarations": _FUNCTIONS}],
        "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}},
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 320}
    }
    request = Request(
        _API_URL.format(model=GEMINI_MODEL),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
        parsed = _parse_response(data)
        if parsed["kind"] == "action":
            action = parsed["action"]
            arguments = parsed["arguments"]
            ack = _action_ack(action, message)
            with _LOCK:
                _HISTORY.append({"role": "user", "parts": [{"text": message[:2000]}]})
                _HISTORY.append({"role": "model", "parts": [{"text": "Requested Android action: " + action}]})
            return {
                "intent": "device_action",
                "action": action,
                "arguments": arguments,
                "message": ack,
            }
        answer = parsed.get("text") or "Maaf karna bhai, is baar baat saaf samajh nahi aayi. Ek baar phir bolo."
        with _LOCK:
            _HISTORY.append({"role": "user", "parts": [{"text": message[:2000]}]})
            _HISTORY.append({"role": "model", "parts": [{"text": answer[:2000]}]})
        return {"intent": "chat", "message": answer}
    except HTTPError as exc:
        if exc.code == 429:
            detail = "Gemini ki request limit abhi poori hai. Thodi der baad dobara koshish karo."
        elif exc.code in (401, 403):
            detail = "Gemini API key ya uski permission check karni hogi."
        else:
            detail = "Gemini server se abhi jawab nahi mila."
        return {"intent": "chat", "message": detail}
    except (URLError, TimeoutError, OSError, ValueError, TypeError, KeyError, IndexError):
        return {"intent": "chat", "message": "Gemini se connection nahi ho paaya. Internet aur API settings check karni hongi."}
