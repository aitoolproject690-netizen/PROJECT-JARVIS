import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app.database as database
import app.llm as llm


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class ConversationContextTests(unittest.TestCase):
    def setUp(self):
        llm.clear_conversation()
        self.requests = []
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "jarvis-test.sqlite3"
        database.init_db()

    def tearDown(self):
        llm.clear_conversation()
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def fake_urlopen(self, request, timeout):
        self.requests.append(json.loads(request.data.decode("utf-8")))
        return FakeResponse({
            "choices": [{"message": {"content": "I understand."}}]
        })

    def test_recent_turns_are_sent_as_context(self):
        with patch.object(llm, "LLM_BASE_URL", "http://127.0.0.1:18080/v1"), \
             patch.object(llm, "urlopen", side_effect=self.fake_urlopen), \
             patch.object(llm, "lookup_knowledge", return_value=""):
            llm.chat("Hello JARVIS")
            llm.chat("What did I just say?")

        messages = self.requests[1]["messages"]
        self.assertTrue(any(
            item["role"] == "user" and item["content"] == "Hello JARVIS"
            for item in messages
        ))
        self.assertTrue(any(
            item["role"] == "assistant" and item["content"] == "I understand."
            for item in messages
        ))

    def test_clear_conversation_removes_prior_context(self):
        with patch.object(llm, "LLM_BASE_URL", "http://127.0.0.1:18080/v1"), \
             patch.object(llm, "urlopen", side_effect=self.fake_urlopen), \
             patch.object(llm, "lookup_knowledge", return_value=""):
            llm.chat("First private test phrase")
            llm.clear_conversation()
            llm.chat("What do you know?")

        messages = self.requests[1]["messages"]
        self.assertFalse(any(
            item.get("content") == "First private test phrase"
            for item in messages
        ))

    def test_explicit_fact_is_saved_and_survives_chat_clear(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            confirmation = llm.chat("Mere pasandida rang neeli hai. Is baat ko yaad rakhna.")
            self.assertIn("saved memory", confirmation.casefold())
            llm.clear_conversation()
            answer = llm.chat("Mera pasandida rang kya hai?")
        self.assertIn("neeli", answer.casefold())

    def test_devanagari_personal_fact_answer(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            llm.chat("मेरा पसंदीदा रंग नीला है, इसे याद रखना।")
            answer = llm.chat("मेरा पसंदीदा रंग क्या है?")
        self.assertIn("नीला", answer)

    def test_live_question_is_not_guessed_without_search(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            answer = llm.chat("आज की खबरें बताओ")
        self.assertIn("लाइव-सर्च", answer)

    def test_calculation_does_not_call_local_model(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            self.assertEqual(llm.chat("2 + 2"), "Hisab: 4")

    def test_hinglish_multiplication_is_calculated(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            self.assertEqual(llm.chat("15 ka 4 guna kitna hota hai?"), "Hisab: 60")

    def test_garbled_voice_math_requests_clarification(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            answer = llm.chat("15 गुना किताब 600 लीटर")
        self.assertIn("गणित का सवाल साफ़ नहीं", answer)

    def test_bad_shop_day_gets_empathetic_reply_without_model(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            for phrase in ("Aaj dukan main acha nahi laga", "Shop pe mood kharab hai"):
                with self.subTest(phrase=phrase):
                    answer = llm.chat(phrase)
                    self.assertIn("Kya hua bhai?", answer)
                    self.assertIn("grahak kam aaye", answer)
                    self.assertIn("main sun raha hoon", answer)
                    self.assertNotIn("प्रभावित", answer)

    def test_general_emotional_distress_gets_language_matched_support_without_model(self):
        cases = (
            ("Mera man thoda pareshan hai", "Kya hua bhai?"),
            ("Mujhe bahut tension ho rahi hai", "Kya hua bhai?"),
            ("I feel sad today", "I'm sorry you're feeling this way."),
            ("I'm feeling anxious today", "I'm sorry you're feeling this way."),
            ("I am worried about everything", "I'm sorry you're feeling this way."),
            ("I've been feeling lonely", "I'm sorry you're feeling this way."),
            ("I don't feel okay", "I'm sorry you're feeling this way."),
        )
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            for phrase, expected in cases:
                with self.subTest(phrase=phrase):
                    answer = llm.chat(phrase)
                    self.assertIn(expected, answer)
                    self.assertNotIn("dukaan", answer.casefold())
                    if phrase.startswith(("I ", "I'm", "I've")):
                        self.assertNotIn("bhai", answer.casefold())
                        self.assertNotIn("pareshan", answer.casefold())

    def test_devanagari_general_emotional_distress_gets_hindi_support(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            answer = llm.chat("मेरा मन थोड़ा परेशान है")
        self.assertIn("क्या हुआ भाई?", answer)
        self.assertIn("मन परेशान है", answer)
        self.assertNotIn("दुकान", answer)

    def test_english_shop_feeling_gets_english_support_without_model(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            answer = llm.chat("I felt disappointed at my shop today")
        self.assertIn("difficult day at your shop", answer)
        self.assertIn("I'm here to listen", answer)
        self.assertNotIn("Kya hua bhai", answer)

    def test_devanagari_bad_shop_day_gets_devanagari_reply(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            answer = llm.chat("आज दुकान में अच्छा नहीं लगा")
        self.assertIn("क्या हुआ भाई?", answer)
        self.assertIn("मैं सुन रहा हूँ", answer)

    def test_low_customer_shop_question_gets_practical_answer_without_model(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            answer = llm.chat("Aaj dukan mein grahak kam aaye, kya karun?")
        self.assertIn("Roz bikne wale items", answer)
        self.assertIn("price", answer)
        self.assertNotIn("neela", answer.casefold())

    def test_model_prompt_history_is_bounded(self):
        for index in range(7):
            llm._remember("user " + str(index) + " x" * 300, "assistant " + str(index) + " y" * 300)
        history = llm._prompt_history()
        self.assertLessEqual(len(history), 8)
        self.assertLessEqual(sum(len(item["content"]) for item in history), 1800)


if __name__ == "__main__":
    unittest.main()
