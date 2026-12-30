"""Deterministic routing for explicit Android phone commands."""
import re

_OPEN_WORDS = (
    r"(?:open|launch|start|kholo|khol|khol do|app kholo|app khol|"
    r"chalu karo|shuru karo|खोलो|खोल दो|चालू करो)"
)
_PLAY_WORDS = (
    r"(?:play|search|find|chala|chalao|chala do|bajao|khojo|dhundo|"
    r"ढूंढो|चलाओ|चला दो|बजाओ|खोजो|laga|lagao|laga do|dikhao|dikha do)"
)
_BANKING_TERMS = re.compile(
    r"\b(?:bank|banking|upi|gpay|google pay|phonepe|paytm|bhim|net banking|"
    r"account balance|bank balance|account statement|debit card|credit card|"
    r"ifsc|imps|neft|rtgs|money transfer|bank transfer|fund transfer|transfer money|transfer funds|payment|paise bhej|paisa bhej)\b",
    re.I,
)
_ACTION_CUES = re.compile(
    r"\b(?:open|kholo|khol|check|dikhao|batao|balance|transfer|pay|payment|"
    r"bhej|send|kar do|karo|chalu|start|use|login)\b",
    re.I,
)
_CALL_SUMMARY = re.compile(
    r"\b(?:call|phone|फोन|कॉल)\b.*\b(?:baad|bad me|baad mein|after|record|"
    r"sun(?:na|kar)?|suna|bata(?:na|o)|kya bola|kya kaha|summary|transcribe)\b",
    re.I,
)


def _result(action, arguments, message):
    return {
        "intent": "device_action",
        "action": action,
        "arguments": arguments,
        "message": message,
    }


def detect_device_command(message: str):
    """Route explicit, bounded phone actions before conversational AI."""
    text = " ".join(str(message or "").casefold().split())
    if not text:
        return None

    # Financial apps and financial operations are deliberately outside JARVIS.
    if _BANKING_TERMS.search(text) and _ACTION_CUES.search(text):
        return {
            "intent": "chat",
            "message": "Banking, bank accounts, UPI, payments aur money-transfer ke kaam JARVIS nahi karega. Ye hamesha band rahenge.",
        }

    # A normal cellular call cannot be secretly captured/transcribed by this app.
    if _CALL_SUMMARY.search(text):
        return {
            "intent": "chat",
            "message": "Main contact ka dialer khol sakta hoon, lekin normal SIM call ki dono taraf ki awaaz ko background mein record ya sun kar baad mein summary dena Android par is app se supported nahi hai. Main call recording ka jhootha wada nahi karunga.",
        }

    # Normalize an optional wake word for the explicit contact/action patterns below.
    command_text = " ".join(str(message or "").split())
    command_text = re.sub(r"^(?:jarvis|please|bhai)\s*[,،]?\s*", "", command_text, flags=re.IGNORECASE).strip()

    # Contact calls are routed locally too, so basic calling does not depend on Gemini.
    call_prefix = re.fullmatch(r"(?:call|dial|कॉल|डायल)\s+(.+)", command_text, flags=re.IGNORECASE)
    if call_prefix:
        target = re.sub(r"\s+(?:ko|please|karo|kar do|कॉल करो)$", "", call_prefix.group(1)).strip(" ,.!?।")
        if target and target.casefold() not in {"me", "myself", "mujhe", "khud", "karo"}:
            return _result(
                "place_call", {"contact_name_or_number": target[:100]},
                "Phone dialer khol raha hoon. Number dekhkar call laga lena.",
            )

    call_suffix = re.fullmatch(
        r"(.+?)\\s+(?:ko|को)\\s+(?:call|phone|कॉल|फोन)\\s+"
        r"(?:karo|kar do|lagao|laga do|milao|mila do|karna hai|"
        r"करो|कर दो|लगाओ|लगा दो|मिलाओ|मिला दो)",
        command_text,
        flags=re.IGNORECASE,
    )
    if call_suffix:
        target = call_suffix.group(1).strip(" ,.!?।")
        if target:
            return _result(
                "place_call", {"contact_name_or_number": target[:100]},
                "Phone dialer khol raha hoon. Number dekhkar call laga lena.",
            )

    # Messages are prepared as drafts only; Android still requires the user to Send.
    whatsapp_pattern = r"(?:whats ?app|watsapp|व्हाट्सऐप|व्हाट्सएप)"
    whatsapp_patterns = (
        rf"^{whatsapp_pattern}\s+(?:(?:par|pe|mein|me|पर|पे|में)\s+)?"
        r"(.+?)\s+ko\s+(?:message|msg|मैसेज)\s+"
        r"(?:bhejo|bhej do|send karo|send kar do|likho|likh do|भेजो|भेज दो)"
        r"\s*[:,-]?\s*(.+)$",
        rf"^(.+?)\s+ko\s+{whatsapp_pattern}\s+(?:par|pe|mein|me|पर|पे|में)\s+"
        r"(?:message|msg|मैसेज)\s+"
        r"(?:bhejo|bhej do|send karo|send kar do|likho|likh do|भेजो|भेज दो)"
        r"\s*[:,-]?\s*(.+)$",
    )
    for pattern in whatsapp_patterns:
        match = re.fullmatch(pattern, command_text, flags=re.IGNORECASE)
        if match:
            contact = match.group(1).strip(" ,.!?।")
            spoken_message = re.sub(
                r"^(?:ki|yeh|ye|कि|यह)\s+", "", match.group(2)
            ).strip()
            if contact and spoken_message and len(contact) <= 100 and len(spoken_message) <= 1200:
                return _result(
                    "send_whatsapp_message",
                    {"contact_name": contact, "message": spoken_message},
                    "WhatsApp chat aur message draft khol raha hoon. Review karke Send dabana.",
                )

    instagram_pattern = r"(?:instagram|insta|इंस्टाग्राम)"
    instagram_patterns = (
        rf"^{instagram_pattern}\s+(?:par|pe|पर|पे)\s+"
        r"(@?[a-z0-9._]{1,30})\s+ko\s+(?:dm|message|msg|मैसेज)\s+"
        r"(?:bhejo|bhej do|send karo|likho|भेजो|भेज दो)\s*[:,-]?\s*(.+)$",
        rf"^(@?[a-z0-9._]{1,30})\s+ko\s+{instagram_pattern}\s+(?:par|pe|पर|पे)\s+"
        r"(?:dm|message|msg|मैसेज)\s+"
        r"(?:bhejo|bhej do|send karo|likho|भेजो|भेज दो)\s*[:,-]?\s*(.+)$",
    )
    for pattern in instagram_patterns:
        match = re.fullmatch(pattern, command_text, flags=re.IGNORECASE)
        if match:
            username = match.group(1).lstrip("@")
            spoken_message = re.sub(
                r"^(?:ki|yeh|ye|कि|यह)\s+", "", match.group(2)
            ).strip()
            if spoken_message:
                return _result(
                    "send_instagram_message",
                    {"username": username, "message": spoken_message[:1200]},
                    "Instagram DM khol raha hoon. Message paste karke Send dabana.",
                )

    if re.search(r"(?:flashlight|flash light|torch|फ्लैशलाइट|टॉर्च)", text):
        on_words = r"(?:on|chalu|jala|jalao|jalaa|चालू|जला|जलाओ)"
        off_words = r"(?:off|band|bujha|bujhao|बंद|बुझा|बुझाओ)"
        if re.search(rf"\b{on_words}\b", text):
            return _result("set_flashlight", {"enabled": True}, "Flashlight on kar raha hoon.")
        if re.search(rf"\b{off_words}\b", text):
            return _result("set_flashlight", {"enabled": False}, "Flashlight off kar raha hoon.")

    if re.search(r"(?:volume|awaaz|आवाज़|आवाज|वॉल्यूम)", text):
        if re.search(r"\b(?:up|badha|badhao|tez|increase|loud|ऊपर|बढ़ा|तेज)\b", text):
            return _result("adjust_volume", {"direction": "up"}, "Media volume badha raha hoon.")
        if re.search(r"\b(?:down|kam|ghata|ghatao|decrease|low|नीचे|कम|घटा)\b", text):
            return _result("adjust_volume", {"direction": "down"}, "Media volume kam kar raha hoon.")

    if re.search(r"\b(?:wifi|wi-fi|वाई.?फाई)\b", text):
        if re.search(r"\b(?:on|off|chalu|band|settings|setting|karo|करो|चालू|बंद)\b", text):
            return _result(
                "open_system_panel", {"panel": "wifi"},
                "Wi-Fi ka system panel khol raha hoon. Android mein yahin se toggle karna hoga.",
            )

    if re.search(r"\b(?:bluetooth|ब्लूटूथ)\b", text):
        if re.search(r"\b(?:on|off|chalu|band|settings|setting|karo|करो|चालू|बंद)\b", text):
            return _result(
                "open_system_panel", {"panel": "bluetooth"},
                "Bluetooth settings khol raha hoon. Android mein yahin se toggle karna hoga.",
            )

    youtube_query = re.search(
        rf"(?:youtube|यूट्यूब)\s+(?:(?:par|pe|me|mein|में|app)\s*)?(.+?)\s+{_PLAY_WORDS}(?:\s+(?:karo|kar do|do))?$",
        text,
    )
    if youtube_query:
        query = youtube_query.group(1).strip(" ,.!?।")
        query = re.sub(r"^(?:please|bhai|jarvis)\s+", "", query)
        if query:
            return _result(
                "play_youtube", {"query": query[:180]},
                "YouTube par search results khol raha hoon. Video chunne ke baad playback shuru hoga.",
            )

    app_patterns = (
        ("youtube", r"(?:youtube|यूट्यूब)"),
        ("whatsapp", r"(?:whats ?app|watsapp|व्हाट्सऐप|व्हाट्सएप)"),
        ("instagram", r"(?:instagram|इंस्टाग्राम)"),
        ("phone", r"(?:phone|dialer|फोन|डायलर)"),
        ("chrome", r"(?:chrome|browser|क्रोम|ब्राउज़र)"),
        ("maps", r"(?:google maps|maps|मैप्स|नक्शा)"),
        ("camera", r"(?:camera|कैमरा)"),
        ("settings", r"(?:settings|setting|सेटिंग्स|सेटिंग)"),
        ("messages", r"(?:messages|sms app|संदेश)"),
        ("clock", r"(?:clock|alarm app|घड़ी|अलार्म)"),
        ("calculator", r"(?:calculator|calc|कैलकुलेटर)"),
    )
    if re.search(_OPEN_WORDS, text):
        for app, pattern in app_patterns:
            if re.search(pattern, text):
                return _result("open_app", {"app": app}, "App khol raha hoon.")

    return None
