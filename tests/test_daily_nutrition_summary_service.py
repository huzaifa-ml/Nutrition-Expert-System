
import unittest
import sqlite3
import tempfile
from pathlib import Path
from datetime import date

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)
from src.nutrition_expert.services.meal_log_service import MealLogService
from src.nutrition_expert.services.daily_nutrition_summary_service import (
    DailyNutritionSummaryService,
)


class TestDailyNutritionSummaryService(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_directory = tempfile.TemporaryDirectory()

        project_root = Path(__file__).resolve().parents[1]
        source_database_path = project_root / "nutrition.db"

        if not source_database_path.exists():
            raise FileNotFoundError(
                f"Project database was not found: {source_database_path}"
            )

        temporary_database_path = (
            Path(cls.temp_directory.name) / "daily_summary_test.db"
        )

        source_connection = sqlite3.connect(
            f"{source_database_path.as_uri()}?mode=ro",
            uri=True,
        )
        destination_connection = sqlite3.connect(
            temporary_database_path
        )

        try:
            source_connection.backup(destination_connection)
        finally:
            destination_connection.close()
            source_connection.close()

        cls.db = DatabaseManager(temporary_database_path)

    @classmethod
    def tearDownClass(cls):
        cls.temp_directory.cleanup()

    def setUp(self):
        self.session_manager = SessionManager()

        self.profiles = UserProfileService(
            database_manager=self.db,
            session_manager=self.session_manager,
        )

        self.meals = MealLogService(
            database_manager=self.db,
            session_manager=self.session_manager,
        )

        self.summary_service = DailyNutritionSummaryService(
            database_manager=self.db,
            session_manager=self.session_manager,
        )

        self.created_user_ids = []

        self.user_id = self.create_test_profile(
            name="Daily Summary Test"
        )

        self.test_date = date.today().isoformat()

        self.login_as(self.user_id)

    def tearDown(self):
        self.session_manager.logout()

        connection = self.db.get_connection()

        try:
            connection.execute("BEGIN")

            for user_id in self.created_user_ids:
                connection.execute(
                    "DELETE FROM meal_logs WHERE user_id = ?",
                    (user_id,),
                )

                connection.execute(
                    "DELETE FROM recommendations WHERE user_id = ?",
                    (user_id,),
                )

                connection.execute(
                    "DELETE FROM user_profiles WHERE user_id = ?",
                    (user_id,),
                )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    # --------------------------------------------------
    # Test fixture helpers
    # --------------------------------------------------

    def create_test_profile(
        self,
        name="Daily Summary Test",
        age=25,
        sex="male",
        height_cm=175,
        weight_kg=70,
        activity_level="moderate",
        goal="maintenance",
    ):
        profile_data = self.profiles._validate_profile_data({
            "name": name,
            "age": age,
            "sex": sex,
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "activity_level": activity_level,
            "goal": goal,
        })

        connection = self.db.get_connection()

        try:
            cursor = connection.execute(
                """
                INSERT INTO user_profiles (
                    name,
                    age,
                    sex,
                    height_cm,
                    weight_kg,
                    activity_level,
                    goal
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_data["name"],
                    profile_data["age"],
                    profile_data["sex"],
                    profile_data["height_cm"],
                    profile_data["weight_kg"],
                    profile_data["activity_level"],
                    profile_data["goal"],
                ),
            )

            user_id = cursor.lastrowid
            connection.commit()

            self.created_user_ids.append(user_id)

            return user_id

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    def login_as(self, user_id):
        self.session_manager.logout()

        connection = self.db.get_connection()

        try:
            row = connection.execute(
                """
                SELECT *
                FROM user_profiles
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()

            if row is None:
                raise ValueError("Test profile does not exist.")

            profile = dict(row)

        finally:
            connection.close()

        self.session_manager.login(profile)

    # --------------------------------------------------
    # Constructor validation
    # --------------------------------------------------

    def test_service_requires_session_manager(self):
        with self.assertRaises(ValueError):
            DailyNutritionSummaryService(self.db)

    # --------------------------------------------------
    # Daily summary calculations
    # --------------------------------------------------

    def test_empty_daily_summary(self):
        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        self.assertEqual(result["food_count"], 0)
        self.assertFalse(
            result["data_quality"]["has_logged_foods"]
        )

        # No recorded meals means actual intake is unavailable,
        # not a measured zero-calorie intake.
        self.assertIsNone(
            result["daily_totals"]["Energy"]["total"]
        )
        self.assertEqual(
            result["food_group_quality"]["logged_entry_count"], 0
        )
        self.assertFalse(
            result["food_group_totals"]["nuts_g"]["available"]
        )

    def _food_id(self, name):
        connection = self.db.get_connection()
        try:
            row = connection.execute(
                "SELECT food_id FROM foods WHERE lower(name) = lower(?)",
                (name,),
            ).fetchone()
            self.assertIsNotNone(row, f"Missing test food: {name}")
            return row["food_id"]
        finally:
            connection.close()

    def test_food_groups_aggregate_multiple_foods_and_quantities(self):
        self.meals.create_meal_log(
            self.user_id, self._food_id("Almonds"), 100,
            "breakfast", self.test_date,
        )
        self.meals.create_meal_log(
            self.user_id, self._food_id("Walnuts, English"), 50,
            "snack", self.test_date,
        )

        result = self.summary_service.get_daily_summary(
            self.user_id, self.test_date
        )
        groups = result["food_group_totals"]

        self.assertTrue(result["food_group_quality"]["measurements_available"])
        self.assertEqual(groups["nuts_g"]["total"], 150.0)
        self.assertEqual(groups["nuts_g"]["food_count"], 2)
        self.assertEqual(groups["plant_protein_g"]["total"], 150.0)
        self.assertEqual(groups["fruits_g"]["total"], 0.0)

    def test_database_categories_account_for_non_food_group_meats(self):
        self.meals.create_meal_log(
            self.user_id, self._food_id("Chicken breast, without skin, raw"),
            300, "lunch", self.test_date,
        )
        self.meals.create_meal_log(
            self.user_id, self._food_id("Beef liver, raw"),
            200, "dinner", self.test_date,
        )
        self.meals.create_meal_log(
            self.user_id, self._food_id("Almonds"),
            100, "snack", self.test_date,
        )

        result = self.summary_service.get_daily_summary(
            self.user_id, self.test_date
        )

        self.assertTrue(result["food_group_quality"]["measurements_available"])
        self.assertEqual(result["food_group_quality"]["classified_food_count"], 3)
        self.assertEqual(result["food_group_totals"]["nuts_g"]["total"], 100.0)
        self.assertEqual(result["food_group_totals"]["eggs_g"]["total"], 0.0)

    def test_unknown_food_classification_stays_unavailable_and_is_reported(self):
        connection = self.db.get_connection()
        try:
            cursor = connection.execute(
                "INSERT INTO foods (name, category, dietary_type) VALUES (?, ?, ?)",
                ("Test Mystery Food", None, "unknown"),
            )
            food_id = cursor.lastrowid
            connection.commit()
        finally:
            connection.close()

        try:
            self.meals.create_meal_log(
                self.user_id, food_id, 75, "snack", self.test_date
            )
            result = self.summary_service.get_daily_summary(
                self.user_id, self.test_date
            )
            quality = result["food_group_quality"]

            self.assertFalse(quality["classification_complete"])
            self.assertEqual(quality["unclassified_foods"], ["Test Mystery Food"])
            self.assertFalse(result["food_group_totals"]["nuts_g"]["available"])
            self.assertIsNone(result["food_group_totals"]["nuts_g"]["total"])
        finally:
            connection = self.db.get_connection()
            try:
                connection.execute(
                    "DELETE FROM meal_logs WHERE user_id = ? AND food_id = ?",
                    (self.user_id, food_id),
                )
                connection.execute("DELETE FROM foods WHERE food_id = ?", (food_id,))
                connection.commit()
            finally:
                connection.close()

    def test_food_group_totals_are_user_scoped(self):
        other_user_id = self.create_test_profile(name="Group Isolation User")
        self.login_as(other_user_id)
        self.meals.create_meal_log(
            other_user_id, self._food_id("Bananas, raw"), 300,
            "breakfast", self.test_date,
        )

        self.login_as(self.user_id)
        self.meals.create_meal_log(
            self.user_id, self._food_id("Almonds"), 80,
            "breakfast", self.test_date,
        )
        result = self.summary_service.get_daily_summary(
            self.user_id, self.test_date
        )

        self.assertEqual(result["food_group_totals"]["nuts_g"]["total"], 80.0)
        self.assertEqual(result["food_group_totals"]["fruits_g"]["total"], 0.0)

    def test_single_food_nutrient_calculation(self):
        self.meals.create_meal_log(
            self.user_id,
            food_id=4,
            quantity_grams=200,
            meal_type="lunch",
            meal_date=self.test_date,
        )

        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        self.assertEqual(result["food_count"], 1)
        self.assertEqual(
            result["daily_totals"]["Energy"]["total"],
            260.0,
        )
        self.assertEqual(
            result["daily_totals"]["Protein"]["total"],
            5.38,
        )

    def test_multiple_foods_daily_totals(self):
        self.meals.create_meal_log(
            self.user_id, 4, 200, "lunch", self.test_date
        )
        self.meals.create_meal_log(
            self.user_id, 3, 100, "breakfast", self.test_date
        )

        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        self.assertEqual(result["food_count"], 2)
        self.assertEqual(
            result["daily_totals"]["Energy"]["total"],
            349.0,
        )

    def test_meal_wise_breakdown(self):
        self.meals.create_meal_log(
            self.user_id, 3, 100, "breakfast", self.test_date
        )
        self.meals.create_meal_log(
            self.user_id, 4, 200, "lunch", self.test_date
        )

        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        breakfast = result["meal_breakdown"]["breakfast"]
        lunch = result["meal_breakdown"]["lunch"]

        self.assertEqual(breakfast["food_count"], 1)
        self.assertEqual(lunch["food_count"], 1)
        self.assertEqual(
            breakfast["nutrients"]["Energy"]["total"],
            89.0,
        )
        self.assertEqual(
            lunch["nutrients"]["Energy"]["total"],
            260.0,
        )

    def test_individual_food_details(self):
        self.meals.create_meal_log(
            self.user_id, 3, 150, "snack", self.test_date
        )

        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        food = result["meal_breakdown"]["snack"]["foods"][0]

        self.assertEqual(food["food_id"], 3)
        self.assertEqual(food["quantity_grams"], 150.0)
        self.assertEqual(
            food["nutrients"]["Energy"]["amount"],
            133.5,
        )

    def test_date_filtering(self):
        self.meals.create_meal_log(
            self.user_id, 4, 200, "lunch", self.test_date
        )

        result = self.summary_service.get_daily_summary(
            self.user_id,
            "2020-01-01",
        )

        self.assertEqual(result["food_count"], 0)

    # --------------------------------------------------
    # Validation and authentication
    # --------------------------------------------------

    def test_invalid_user_id(self):
        with self.assertRaises(ValueError):
            self.summary_service.get_daily_summary(
                0,
                self.test_date,
            )

    def test_nonexistent_user(self):
        nonexistent_id = 999999999

        self.session_manager.logout()
        self.session_manager.login({
            "user_id": nonexistent_id,
            "name": "Missing Test Profile",
        })

        with self.assertRaises(ValueError):
            self.summary_service.get_daily_summary(
                nonexistent_id,
                self.test_date,
            )

    def test_invalid_date(self):
        with self.assertRaises(ValueError):
            self.summary_service.get_daily_summary(
                self.user_id,
                "08-11-2026",
            )

    # --------------------------------------------------
    # Missing nutrient data
    # --------------------------------------------------

    def test_missing_nutrient_handling(self):
        connection = self.db.get_connection()

        try:
            original_record = connection.execute(
                """
                SELECT *
                FROM food_nutrients
                WHERE food_id = 3
                  AND nutrient_id = 5
                """
            ).fetchone()

            self.assertIsNotNone(original_record)
            original_record = dict(original_record)

            connection.execute(
                """
                DELETE FROM food_nutrients
                WHERE food_id = 3
                  AND nutrient_id = 5
                """
            )
            connection.commit()

        finally:
            connection.close()

        try:
            self.meals.create_meal_log(
                self.user_id,
                3,
                100,
                "breakfast",
                self.test_date,
            )

            result = self.summary_service.get_daily_summary(
                self.user_id,
                self.test_date,
            )

            fiber = result["daily_totals"]["Dietary Fiber"]

            self.assertIsNone(fiber["total"])
            self.assertFalse(fiber["complete"])
            self.assertEqual(fiber["missing_food_count"], 1)

        finally:
            connection = self.db.get_connection()

            try:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO food_nutrients (
                        food_id,
                        nutrient_id,
                        amount,
                        basis_grams,
                        source_id
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        original_record["food_id"],
                        original_record["nutrient_id"],
                        original_record["amount"],
                        original_record["basis_grams"],
                        original_record["source_id"],
                    ),
                )
                connection.commit()

            finally:
                connection.close()

    # --------------------------------------------------
    # Calorie target progress
    # --------------------------------------------------

    def test_calorie_target_progress(self):
        self.meals.create_meal_log(
            self.user_id, 4, 200, "lunch", self.test_date
        )

        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        progress = result["daily_calorie_progress"]

        self.assertEqual(progress["status"], "calculated")
        self.assertGreater(progress["daily_target"], 0)
        self.assertEqual(progress["consumed"], 260.0)
        self.assertGreater(progress["percentage_consumed"], 0)

        self.assertAlmostEqual(
            progress["remaining_or_over"],
            progress["daily_target"] - 260.0,
            places=2,
        )

    def test_empty_day_calorie_progress(self):
        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        progress = result["daily_calorie_progress"]

        # An empty log cannot establish actual daily intake.
        self.assertEqual(progress["status"], "no_meals_logged")

    def test_underweight_weight_loss_target_blocked(self):
        self.profiles.update_profile(
            self.user_id,
            weight_kg=45,
            height_cm=175,
            goal="weight_loss",
        )

        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        progress = result["daily_calorie_progress"]

        self.assertEqual(
            progress["status"],
            "blocked_underweight",
        )
        self.assertIsNone(progress["daily_target"])
        self.assertIsNone(progress["remaining_or_over"])
        self.assertIsNotNone(progress["message"])

    def test_incomplete_energy_data_blocks_progress(self):
        connection = self.db.get_connection()

        try:
            original_record = connection.execute(
                """
                SELECT *
                FROM food_nutrients
                WHERE food_id = 3
                  AND nutrient_id = 1
                """
            ).fetchone()

            self.assertIsNotNone(original_record)
            original_record = dict(original_record)

            connection.execute(
                """
                DELETE FROM food_nutrients
                WHERE food_id = 3
                  AND nutrient_id = 1
                """
            )
            connection.commit()

        finally:
            connection.close()

        try:
            self.meals.create_meal_log(
                self.user_id,
                3,
                100,
                "breakfast",
                self.test_date,
            )

            result = self.summary_service.get_daily_summary(
                self.user_id,
                self.test_date,
            )

            progress = result["daily_calorie_progress"]

            self.assertEqual(
                progress["status"],
                "incomplete_nutrient_data",
            )
            self.assertIsNone(progress["consumed"])
            self.assertIsNone(
                progress["percentage_consumed"]
            )

        finally:
            connection = self.db.get_connection()

            try:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO food_nutrients (
                        food_id,
                        nutrient_id,
                        amount,
                        basis_grams,
                        source_id
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        original_record["food_id"],
                        original_record["nutrient_id"],
                        original_record["amount"],
                        original_record["basis_grams"],
                        original_record["source_id"],
                    ),
                )
                connection.commit()

            finally:
                connection.close()

    # --------------------------------------------------
    # Account isolation
    # --------------------------------------------------

    def test_other_users_meals_are_not_included(self):
        other_user_id = self.create_test_profile(
            name="Another User",
            age=30,
            sex="female",
            height_cm=165,
            weight_kg=60,
            activity_level="light",
            goal="maintenance",
        )

        self.login_as(other_user_id)

        self.meals.create_meal_log(
            other_user_id,
            food_id=4,
            quantity_grams=200,
            meal_type="lunch",
            meal_date=self.test_date,
        )

        self.login_as(self.user_id)

        self.meals.create_meal_log(
            self.user_id,
            food_id=3,
            quantity_grams=100,
            meal_type="breakfast",
            meal_date=self.test_date,
        )

        result = self.summary_service.get_daily_summary(
            self.user_id,
            self.test_date,
        )

        self.assertEqual(result["user_id"], self.user_id)
        self.assertEqual(
            result["user_name"],
            "Daily Summary Test",
        )
        self.assertEqual(result["food_count"], 1)
        self.assertEqual(
            result["daily_totals"]["Energy"]["total"],
            89.0,
        )
        self.assertEqual(
            result["meal_breakdown"]["breakfast"]["food_count"],
            1,
        )
        self.assertEqual(
            result["meal_breakdown"]["lunch"]["food_count"],
            0,
        )

    def test_summary_rejects_another_users_id(self):
        other_user_id = self.create_test_profile(
            name="Another Summary User",
            age=30,
            sex="female",
            height_cm=165,
            weight_kg=60,
            activity_level="light",
            goal="maintenance",
        )

        with self.assertRaises(PermissionError):
            self.summary_service.get_daily_summary(
                other_user_id,
                self.test_date,
            )

    def test_summary_requires_authenticated_session(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.summary_service.get_daily_summary(
                self.user_id,
                self.test_date,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
