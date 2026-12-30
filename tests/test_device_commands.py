import unittest

from app.device_commands import detect_device_command


class DeviceCommandTests(unittest.TestCase):
    def test_open_youtube_in_hinglish(self):
        result = detect_device_command("YouTube kholo")
        self.assertEqual(result["intent"], "device_action")
        self.assertEqual(result["action"], "open_app")
        self.assertEqual(result["arguments"], {"app": "youtube"})

    def test_open_whatsapp_with_app_khol_wording(self):
        result = detect_device_command("watsapp app khol")
        self.assertEqual(result["action"], "open_app")
        self.assertEqual(result["arguments"], {"app": "whatsapp"})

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

    def test_search_youtube_cartoon_laga(self):
        result = detect_device_command("YouTube par cartoon laga")
        self.assertEqual(result["action"], "play_youtube")
        self.assertEqual(result["arguments"]["query"], "cartoon")

    def test_flashlight_on_and_off(self):
        on = detect_device_command("phone ka flashlight on kar")
        off = detect_device_command("torch band kar do")
        self.assertEqual(on["action"], "set_flashlight")
        self.assertTrue(on["arguments"]["enabled"])
        self.assertFalse(off["arguments"]["enabled"])

    def test_volume_controls(self):
        up = detect_device_command("volume badha do")
        down = detect_device_command("awaaz kam karo")
        self.assertEqual(up["arguments"], {"direction": "up"})
        self.assertEqual(down["arguments"], {"direction": "down"})

    def test_wifi_and_bluetooth_open_system_settings(self):
        wifi = detect_device_command("wifi on kar")
        bluetooth = detect_device_command("bluetooth off karo")
        self.assertEqual(wifi["action"], "open_system_panel")
        self.assertEqual(wifi["arguments"], {"panel": "wifi"})
        self.assertEqual(bluetooth["arguments"], {"panel": "bluetooth"})

    def test_call_contact_in_hinglish_without_gemini(self):
        result = detect_device_command("Papa ko call karo")
        self.assertEqual(result["intent"], "device_action")
        self.assertEqual(result["action"], "place_call")
        self.assertEqual(result["arguments"], {"contact_name_or_number": "Papa"})

    def test_call_phone_number_with_wake_word(self):
        result = detect_device_command("Jarvis, call 9876543210")
        self.assertEqual(result["action"], "place_call")
        self.assertEqual(result["arguments"], {"contact_name_or_number": "9876543210"})

    def test_phone_open_is_not_misread_as_a_call(self):
        result = detect_device_command("phone kholo")
        self.assertEqual(result["action"], "open_app")
        self.assertEqual(result["arguments"], {"app": "phone"})

    def test_whatsapp_message_is_prepared_for_contact(self):
        result = detect_device_command(
            "WhatsApp par Papa ko message bhejo ki main ghar aa raha hoon"
        )
        self.assertEqual(result["action"], "send_whatsapp_message")
        self.assertEqual(result["arguments"], {
            "contact_name": "Papa",
            "message": "main ghar aa raha hoon",
        })

    def test_whatsapp_contact_first_wording(self):
        result = detect_device_command(
            "Mummy ko WhatsApp par message bhejo: ghar aa rahi hoon"
        )
        self.assertEqual(result["action"], "send_whatsapp_message")
        self.assertEqual(result["arguments"], {
            "contact_name": "Mummy",
            "message": "ghar aa rahi hoon",
        })

    def test_instagram_message_requires_exact_username(self):
        result = detect_device_command(
            "Instagram par @rahul_123 ko message bhejo hello bhai"
        )
        self.assertEqual(result["action"], "send_instagram_message")
        self.assertEqual(result["arguments"], {
            "username": "rahul_123",
            "message": "hello bhai",
        })

    def test_call_contact_in_devanagari(self):
        result = detect_device_command("महेंद्र को कॉल करो")
        self.assertEqual(result["action"], "place_call")
        self.assertEqual(result["arguments"], {"contact_name_or_number": "महेंद्र"})

    def test_call_contact_in_devanagari_with_phone_lagao(self):
        result = detect_device_command("महेंद्र को फोन लगाओ")
        self.assertEqual(result["action"], "place_call")
        self.assertEqual(result["arguments"], {"contact_name_or_number": "महेंद्र"})

    def test_call_contact_in_romanized_hinglish(self):
        result = detect_device_command("mahendra ko call karo")
        self.assertEqual(result["action"], "place_call")
        self.assertEqual(result["arguments"], {"contact_name_or_number": "mahendra"})

    def test_ordinary_call_mention_is_not_a_call_command(self):
        self.assertIsNone(detect_device_command("I called Papa yesterday"))

    def test_banking_actions_are_blocked(self):
        for command in (
            "bank app kholo",
            "UPI balance check karo",
            "Google Pay se payment bhejo",
            "PhonePe open karo",
        ):
            result = detect_device_command(command)
            self.assertEqual(result["intent"], "chat")
            self.assertIn("Banking", result["message"])

    def test_non_financial_file_transfer_is_not_blocked(self):
        self.assertIsNone(detect_device_command("photos transfer karo"))

    def test_cellular_call_recording_summary_is_not_promised(self):
        result = detect_device_command(
            "call kar aur baad mein batana kya bola"
        )
        self.assertEqual(result["intent"], "chat")
        self.assertIn("record", result["message"])

    def test_do_not_open_app_when_mentioned_in_chat(self):
        self.assertIsNone(detect_device_command("Mujhe YouTube pasand hai"))

    def test_unknown_command_is_not_routed(self):
        self.assertIsNone(detect_device_command("Hello bhai"))


if __name__ == "__main__":
    unittest.main()
