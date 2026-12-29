from app.device_commands import detect_device_command


def test_open_youtube_in_hinglish():
    result = detect_device_command("YouTube kholo")
    assert result["intent"] == "device_action"
    assert result["action"] == "open_app"
    assert result["arguments"] == {"app": "youtube"}


def test_open_whatsapp_in_hindi():
    result = detect_device_command("व्हाट्सऐप खोलो")
    assert result["action"] == "open_app"
    assert result["arguments"] == {"app": "whatsapp"}


def test_search_youtube_query():
    result = detect_device_command("YouTube par Arijit Singh ke gaane chalao")
    assert result["action"] == "play_youtube"
    assert result["arguments"]["query"] == "arijit singh ke gaane"


def test_do_not_open_app_when_mentioned_in_chat():
    assert detect_device_command("Mujhe YouTube pasand hai") is None


def test_unknown_command_is_not_routed():
    assert detect_device_command("Hello bhai") is None
