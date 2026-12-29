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

    def test_current_facts_are_not_guessed_without_live_search(self):
        plan = make_plan("Who is the current president of India?")
        self.assertEqual(plan["tool"], "live_search_unavailable")
        self.assertEqual(make_plan("Aaj ka weather batao")["tool"], "live_search_unavailable")

    def test_scientific_electric_current_is_not_mistaken_for_live_data(self):
        self.assertEqual(make_plan("What is electric current?")["tool"], "knowledge")

    def test_personal_shop_message_stays_local_chat(self):
        self.assertEqual(make_plan("Aaj dukan mein grahak kam hain")["tool"], "local_model")

    def test_plain_arithmetic_and_percentage(self):
        self.assertEqual(calculate("2 + 3 * 4"), "14")
        plan = make_plan("15% of 200")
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
