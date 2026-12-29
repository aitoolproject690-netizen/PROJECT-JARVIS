import json
import unittest
from unittest.mock import patch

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

    def tearDown(self):
        llm.clear_conversation()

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

    def test_live_question_is_not_guessed_without_search(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            answer = llm.chat("आज की खबरें बताओ")
        self.assertIn("लाइव-सर्च", answer)

    def test_calculation_does_not_call_local_model(self):
        with patch.object(llm, "urlopen", side_effect=AssertionError("model should not be called")):
            self.assertEqual(llm.chat("2 + 2"), "Hisab: 4")


if __name__ == "__main__":
    unittest.main()
