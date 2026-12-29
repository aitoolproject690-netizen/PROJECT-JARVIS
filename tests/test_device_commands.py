import unittest

from app.device_commands import detect_device_command


class DeviceCommandTests(unittest.TestCase):
    def test_open_youtube_in_hinglish(self):
        result = detect_device_command("YouTube kholo")
        self.assertEqual(result["intent"], "device_action")
        self.assertEqual(result["action"], "open_app")
        self.assertEqual(result["arguments"], {"app": "youtube"})

    def test_open_whatsapp_in_hindi(self):
        result = detect_device_command("व्हाट्सऐप खोलो")
        self.assertEqual(result["action"], "open_app")
        self.assertEqual(result["arguments"], {"app": "whatsapp"})

    def test_search_youtube_query(self):
        result = detect_device_command("YouTube par Arijit Singh ke gaane chalao")
        self.assertEqual(result["action"], "play_youtube")
        self.assertEqual(result["arguments"]["query"], "arijit singh ke gaane")

    def test_search_youtube_with_hinglish_karo(self):
        result = detect_device_command("YouTube par CarryMinati search karo")
        self.assertEqual(result["action"], "play_youtube")
        self.assertEqual(result["arguments"]["query"], "carryminati")

    def test_do_not_open_app_when_mentioned_in_chat(self):
        self.assertIsNone(detect_device_command("Mujhe YouTube pasand hai"))

    def test_unknown_command_is_not_routed(self):
        self.assertIsNone(detect_device_command("Hello bhai"))


if __name__ == "__main__":
    unittest.main()
