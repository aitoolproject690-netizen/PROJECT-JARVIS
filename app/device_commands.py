"""Deterministic routing for simple Android app and YouTube commands."""
import re


_OPEN_WORDS = r"(?:open|launch|start|kholo|khol do|chalu karo|shuru karo|खोलो|खोल दो|चालू करो)"
_PLAY_WORDS = r"(?:play|search|find|chalao|chala do|bajao|khojo|dhundo|ढूंढो|चलाओ|चला दो|बजाओ|खोजो)"


def detect_device_command(message: str):
    """Return a validated device action for explicit app commands, else None."""
    text = " ".join(str(message or "").casefold().split())
    if not text:
        return None

    # Search YouTube when the user explicitly asks to play/search a query there.
    youtube_query = re.search(
        rf"(?:youtube|यूट्यूब)\s+(?:par|pe|में|me)?\s*(.+?)\s+{_PLAY_WORDS}(?:\s+(?:karo|kar do|do))?(?:\s+(?:on youtube|youtube par|youtube pe))?$",
        text,
    )
    if youtube_query:
        query = youtube_query.group(1).strip(" ,.!?।")
        query = re.sub(r"^(?:please|bhai|jarvis)\s+", "", query)
        if query:
            return {
                "intent": "device_action",
                "action": "play_youtube",
                "arguments": {"query": query[:180]},
                "message": "YouTube par search kar raha hoon.",
            }

    # A direct request to open YouTube, WhatsApp, Instagram, or the phone app.
    app_patterns = (
        ("youtube", r"(?:youtube|यूट्यूब)"),
        ("whatsapp", r"(?:whatsapp|व्हाट्सऐप|व्हाट्सएप)"),
        ("instagram", r"(?:instagram|इंस्टाग्राम)"),
        ("phone", r"(?:phone|dialer|फोन|डायलर)"),
    )
    if re.search(_OPEN_WORDS, text):
        for app, pattern in app_patterns:
            if re.search(pattern, text):
                return {
                    "intent": "device_action",
                    "action": "open_app",
                    "arguments": {"app": app},
                    "message": "App khol raha hoon.",
                }
    return None
