import unittest

from app.knowledge import _safe_query
from app.llm import _clean_answer, _identity_response


class KnowledgePrivacyTests(unittest.TestCase):
    def test_explicit_general_questions_are_retrievable(self):
        self.assertEqual(_safe_query("What is photosynthesis?"), "What is photosynthesis?")
        self.assertEqual(_safe_query("प्रकाश संश्लेषण क्या है?"), "प्रकाश संश्लेषण क्या है?")

    def test_general_questions_are_not_blocked_by_incidental_words(self):
        self.assertEqual(_safe_query("Tell me about photosynthesis"), "Tell me about photosynthesis")
        self.assertEqual(_safe_query("What is a bank?"), "What is a bank?")
        self.assertEqual(_safe_query("What is a telephone?"), "What is a telephone?")
        self.assertEqual(_safe_query("Photosynthesis kya hota hai?"), "Photosynthesis kya hota hai?")
        self.assertEqual(_safe_query("प्रकाश संश्लेषण क्या होता है?"), "प्रकाश संश्लेषण क्या होता है?")

    def test_normal_chat_is_not_sent_to_public_knowledge_source(self):
        self.assertEqual(_safe_query("Aaj dukan mein grahak kam hain"), "")
        self.assertEqual(_safe_query("Hello Jarvis, kaise ho?"), "")

    def test_personal_and_shop_data_are_never_retrieved(self):
        private_questions = (
            "Mera bank balance kya hai?",
            "What is my phone number?",
            "Mere customer ka udhaar batao",
            "दुकान का हिसाब दिखाओ",
            "Mera address kya hai?",
        )
        for question in private_questions:
            with self.subTest(question=question):
                self.assertEqual(_safe_query(question), "")

    def test_long_numeric_identifiers_are_blocked(self):
        self.assertEqual(_safe_query("What is account 123456789?"), "")


class ResponseQualityTests(unittest.TestCase):
    def test_identity_is_deterministic_in_hinglish(self):
        self.assertIn("JARVIS", _identity_response("tum kaun ho"))

    def test_duplicate_sentences_are_removed(self):
        result = _clean_answer("Aaj baarish hogi. Aaj baarish hogi.", "weather?")
        self.assertEqual(result, "Aaj baarish hogi.")

    def test_unrelated_private_claims_are_removed(self):
        result = _clean_answer(
            "Aaj grahak kam hain. I checked your account number.",
            "Aaj dukan mein grahak kam hain?"
        )
        self.assertEqual(result, "Aaj grahak kam hain.")


if __name__ == "__main__":
    unittest.main()
