import unittest
from app import gemini
from app.assistant import parse_command


class GeminiActionParsingTests(unittest.TestCase):
    def test_valid_youtube_action_is_parsed(self):
        result = gemini._parse_response({
            "candidates": [{
                "content": {"parts": [{
                    "functionCall": {"name": "play_youtube", "args": {"query": "Arijit Singh songs"}}
                }]}
            }]
        })
        self.assertEqual(result, {
            "kind": "action", "action": "play_youtube",
            "arguments": {"query": "Arijit Singh songs"}
        })

    def test_unknown_tool_is_not_executed(self):
        result = gemini._parse_response({
            "candidates": [{
                "content": {"parts": [{
                    "functionCall": {"name": "delete_files", "args": {}}
                }, {"text": "I cannot do that."}]}
            }]
        })
        self.assertEqual(result, {"kind": "text", "text": "I cannot do that."})

    def test_whatsapp_requires_contact_and_message(self):
        self.assertIsNone(gemini._validate_action(
            "send_whatsapp_message", {"contact_name": "Papa"}
        ))
        self.assertIsNotNone(gemini._validate_action(
            "send_whatsapp_message", {"contact_name": "Papa", "message": "Main ghar aa raha hoon"}
        ))

    def test_instagram_username_is_validated(self):
        self.assertIsNone(gemini._validate_action(
            "send_instagram_message", {"username": "name with spaces", "message": "Hello"}
        ))
        self.assertIsNotNone(gemini._validate_action(
            "send_instagram_message", {"username": "rahul_123", "message": "Hello"}
        ))

    def test_open_app_uses_allow_list(self):
        self.assertEqual(gemini._validate_action("open_app", {"app": "settings"}), {"app": "settings"})
        self.assertIsNone(gemini._validate_action("open_app", {"app": "bank"}))
        self.assertEqual(gemini._validate_action("open_app", {"app": "youtube"}), {"app": "youtube"})

    def test_jarvis_wake_word_does_not_swallow_device_command(self):
        result = parse_command("JARVIS, YouTube par Arijit Singh chala")
        self.assertEqual(result["intent"], "unknown")

    def test_history_can_be_cleared(self):
        gemini._HISTORY.append({"role": "user", "parts": [{"text": "test"}]})
        gemini.clear_history()
        self.assertEqual(len(gemini._HISTORY), 0)

    def test_flashlight_tool_requires_boolean(self):
        self.assertEqual(
            gemini._validate_action("set_flashlight", {"enabled": True}),
            {"enabled": True},
        )
        self.assertIsNone(
            gemini._validate_action("set_flashlight", {"enabled": "true"})
        )

    def test_phone_controls_are_allow_listed(self):
        self.assertEqual(
            gemini._validate_action("adjust_volume", {"direction": "up"}),
            {"direction": "up"},
        )
        self.assertIsNone(
            gemini._validate_action("adjust_volume", {"direction": "mute_all"})
        )
        self.assertEqual(
            gemini._validate_action("open_system_panel", {"panel": "wifi"}),
            {"panel": "wifi"},
        )
        self.assertIsNone(
            gemini._validate_action("open_system_panel", {"panel": "airplane"})
        )


if __name__ == "__main__":
    unittest.main()
