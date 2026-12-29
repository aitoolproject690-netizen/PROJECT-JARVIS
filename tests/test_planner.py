import unittest

from app.calculator import calculate, CalculationError
from app.planner import make_plan


class PlannerTests(unittest.TestCase):
    def test_math_is_routed_to_calculator(self):
        plan = make_plan("What is 12 plus 8?")
        self.assertEqual(plan["intent"], "calculation")
        self.assertEqual(plan["tool"], "calculator")
        self.assertEqual(calculate(plan["expression"]), "20")

    def test_hinglish_knowledge_question_is_routed_to_retrieval(self):
        self.assertEqual(make_plan("Photosynthesis kya hai?")["tool"], "knowledge")

    def test_devanagari_knowledge_question_is_routed_to_retrieval(self):
        self.assertEqual(make_plan("प्रकाश संश्लेषण क्या है?")["tool"], "knowledge")

    def test_shop_feeling_routes_to_supportive_response(self):
        phrases = (
            "Aaj dukan main acha nahi laga",
            "Aaj dukaan mein mann nahi laga",
            "Shop pe mood kharab hai",
            "I felt disappointed at my shop today",
            "आज दुकान में अच्छा नहीं लगा",
            "आज दुकान पर मन नहीं लगा",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(make_plan(phrase)["tool"], "shop_feeling")

    def test_general_emotional_distress_is_separate_from_shop_support(self):
        phrases = (
            "Mera man thoda pareshan hai",
            "Mujhe bahut tension ho rahi hai",
            "Mera mood off hai",
            "I feel sad today",
            "I'm feeling anxious today",
            "I am worried about everything",
            "I've been feeling lonely",
            "I don't feel okay",
            "मेरा मन थोड़ा परेशान है",
            "मुझे बहुत तनाव हो रहा है",
            "आज मैं उदास हूँ",
            "मेरा दिल बहुत बेचैन है",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(make_plan(phrase)["tool"], "general_feeling")

        self.assertEqual(make_plan("Aaj dukan main acha nahi laga")["tool"], "shop_feeling")
        self.assertEqual(make_plan("Aaj dukan par grahak kam aaye")["tool"], "shop_advice")

    def test_personal_questions_are_not_sent_to_encyclopedia(self):
        self.assertEqual(make_plan("Mera pasandida rang kya hai?")["tool"], "local_model")
        self.assertEqual(make_plan("मेरी दुकान में ग्राहक कम हैं, क्या करूँ?")["tool"], "shop_advice")

    def test_current_facts_are_not_guessed_without_live_search(self):
        plan = make_plan("Who is the current president of India?")
        self.assertEqual(plan["tool"], "live_search_unavailable")
        self.assertEqual(make_plan("Aaj ka weather batao")["tool"], "live_search_unavailable")

    def test_scientific_electric_current_is_not_mistaken_for_live_data(self):
        self.assertEqual(make_plan("What is electric current?")["tool"], "knowledge")

    def test_personal_shop_message_routes_to_grounded_advice(self):
        self.assertEqual(make_plan("Aaj dukan mein grahak kam hain")["tool"], "shop_advice")

    def test_low_customer_shop_phrasing_routes_to_grounded_advice(self):
        phrases = (
            "Aaj dukaan mein grahak kam aaye, kya karun?",
            "Dukaan mein grahak kam ke liye kya kaam karun?",
            "Tumne apni dukaan mein grahak kaam aaye, kya karna chahiye?",
            "आज दुकान में ग्राहक कम आए, क्या करूँ?",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(make_plan(phrase)["tool"], "shop_advice")

    def test_hinglish_multiplication_phrases(self):
        for phrase in ("15 ka 4 guna kitna hota hai?", "15 guna 4", "15 times 4"):
            plan = make_plan(phrase)
            self.assertEqual(plan["tool"], "calculator", phrase)
            self.assertEqual(calculate(plan["expression"]), "60")

    def test_devanagari_multiplication_phrases(self):
        for phrase in ("15 का 4 गुना कितना होता है?", "15 गुना 4", "१५ गुणा ४ कितना होगा?"):
            plan = make_plan(phrase)
            self.assertEqual(plan["tool"], "calculator", phrase)
            self.assertEqual(calculate(plan["expression"]), "60")

    def test_garbled_spoken_math_is_clarified_not_guessed(self):
        self.assertEqual(make_plan("15 गुना किताब 600 लीटर")["tool"], "calculation_unrecognized")

    def test_plain_arithmetic_and_percentage(self):
        self.assertEqual(calculate("2 + 3 * 4"), "14")
        plan = make_plan("15% of 200")
        self.assertEqual(calculate(plan["expression"]), "30")

    def test_devanagari_percent(self):
        plan = make_plan("200 का 15 प्रतिशत")
        self.assertEqual(plan["tool"], "calculator")
        self.assertEqual(calculate(plan["expression"]), "30")

    def test_division_by_zero_is_reported(self):
        with self.assertRaises(CalculationError):
            calculate("10 / 0")

    def test_python_calls_and_names_are_rejected(self):
        with self.assertRaises(CalculationError):
            calculate("__import__('os').system('id')")

    def test_excessive_power_is_rejected(self):
        with self.assertRaises(CalculationError):
            calculate("2 ** 99")


if __name__ == "__main__":
    unittest.main()
