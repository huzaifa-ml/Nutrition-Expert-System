
import unittest

from src.nutrition_expert.services.nutrition_calculator import (
    NutritionCalculator
)


class TestNutritionCalculator(unittest.TestCase):

    def setUp(self):
        self.calculator = NutritionCalculator()

    def test_bmi_calculation(self):
        bmi = self.calculator.calculate_bmi(70, 175)
        self.assertEqual(bmi, 22.86)

    def test_bmi_categories(self):
        self.assertEqual(
            self.calculator.get_bmi_category(17.5),
            "underweight"
        )
        self.assertEqual(
            self.calculator.get_bmi_category(18.5),
            "normal_weight"
        )
        self.assertEqual(
            self.calculator.get_bmi_category(25),
            "overweight"
        )
        self.assertEqual(
            self.calculator.get_bmi_category(30),
            "obesity_range"
        )

    def test_male_bmr(self):
        result = self.calculator.calculate_bmr(
            25, "male", 70, 175
        )
        self.assertEqual(result, 1673.75)

    def test_female_bmr(self):
        result = self.calculator.calculate_bmr(
            25, "female", 70, 175
        )
        self.assertEqual(result, 1507.75)

    def test_tdee_calculation(self):
        result = self.calculator.calculate_tdee(
            1673.75, "moderate"
        )
        self.assertEqual(result, 2594.31)

    def test_maintenance_target(self):
        result = self.calculator.calculate_calorie_target(
            2500, "maintenance"
        )
        self.assertEqual(result, 2500)

    def test_weight_gain_target(self):
        result = self.calculator.calculate_calorie_target(
            2500, "weight_gain"
        )
        self.assertEqual(result, 2800)

    def test_weight_loss_target(self):
        result = self.calculator.calculate_calorie_target(
            2500, "weight_loss", bmi=24
        )
        self.assertEqual(result, 2100)

    def test_underweight_weight_loss_blocked(self):
        result = self.calculator.calculate_calorie_target(
            2500, "weight_loss", bmi=17
        )
        self.assertIsNone(result)

    def test_underweight_profile_safety_status(self):
        result = self.calculator.calculate_profile(
            age=25,
            sex="male",
            weight_kg=45,
            height_cm=175,
            activity_level="moderate",
            goal="weight_loss"
        )

        self.assertEqual(
            result["nutrition.calorie_target_status"],
            "blocked_underweight"
        )
        self.assertIsNone(
            result["nutrition.daily_calorie_target"]
        )
        self.assertIsNotNone(
            result["nutrition.safety_message"]
        )

    def test_invalid_numeric_inputs(self):
        invalid_values = [
            0,
            -1,
            True,
            float("nan"),
            float("inf"),
            -float("inf")
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.calculator.calculate_bmi(value, 175)

    def test_invalid_age(self):
        for age in [17, 61, True, 25.5, "25"]:
            with self.subTest(age=age):
                with self.assertRaises(ValueError):
                    self.calculator.calculate_bmr(
                        age, "male", 70, 175
                    )

    def test_invalid_sex(self):
        for sex in ["other", "", None, 123]:
            with self.subTest(sex=sex):
                with self.assertRaises(ValueError):
                    self.calculator.calculate_bmr(
                        25, sex, 70, 175
                    )

    def test_invalid_activity_level(self):
        for activity in ["unknown", "", None, 123]:
            with self.subTest(activity=activity):
                with self.assertRaises(ValueError):
                    self.calculator.calculate_tdee(
                        1600, activity
                    )

    def test_invalid_goal(self):
        for goal in ["unknown", "", None, 123]:
            with self.subTest(goal=goal):
                with self.assertRaises(ValueError):
                    self.calculator.calculate_calorie_target(
                        2500, goal
                    )

    def test_invalid_bmi(self):
        for bmi in [0, -1, True, float("nan"), float("inf")]:
            with self.subTest(bmi=bmi):
                with self.assertRaises(ValueError):
                    self.calculator.get_bmi_category(bmi)


if __name__ == "__main__":
    unittest.main(verbosity=2)
