
import unittest
import sqlite3
import tempfile

from pathlib import Path
from datetime import date, timedelta

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)
from src.nutrition_expert.services.meal_log_service import MealLogService
from src.nutrition_expert.services.nutrition_report_service import (
    NutritionReportService,
)


class TestNutritionReportService(unittest.TestCase):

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
            Path(cls.temp_directory.name) / "nutrition_report_test.db"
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

        self.report_service = NutritionReportService(
            database_manager=self.db,
            session_manager=self.session_manager,
        )

        self.created_user_ids = []

        self.user_id = self.create_test_profile(
            name="Nutrition Report Test"
        )

        self.today = date.today()
        self.yesterday = self.today - timedelta(days=1)
        self.two_days_ago = self.today - timedelta(days=2)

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
        name="Nutrition Report Test",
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

    def add_meal(
        self,
        food_id,
        quantity_grams,
        meal_type,
        meal_date,
        user_id=None,
    ):
        return self.meals.create_meal_log(
            user_id=user_id or self.user_id,
            food_id=food_id,
            quantity_grams=quantity_grams,
            meal_type=meal_type,
            meal_date=meal_date,
        )

    def get_report(self, start_date, end_date):
        return self.report_service.get_date_range_report(
            self.user_id,
            start_date,
            end_date,
        )

    # --------------------------------------------------
    # Constructor validation
    # --------------------------------------------------

    def test_service_requires_session_manager(self):
        with self.assertRaises(ValueError):
            NutritionReportService(self.db)

    # --------------------------------------------------
    # Date range validation
    # --------------------------------------------------

    def test_single_day_report(self):
        self.add_meal(
            food_id=4,
            quantity_grams=200,
            meal_type="lunch",
            meal_date=self.today.isoformat(),
        )

        result = self.get_report(
            self.today.isoformat(),
            self.today.isoformat(),
        )

        self.assertEqual(result["day_count"], 1)
        self.assertEqual(
            result["start_date"],
            self.today.isoformat(),
        )
        self.assertEqual(
            result["end_date"],
            self.today.isoformat(),
        )
        self.assertEqual(result["food_count"] if "food_count" in result else result["total_logged_food_count"], 1)

    def test_date_range_is_inclusive(self):
        result = self.get_report(
            self.two_days_ago.isoformat(),
            self.today.isoformat(),
        )

        self.assertEqual(result["day_count"], 3)

        self.assertEqual(
            [
                item["meal_date"]
                for item in result["daily_reports"]
            ],
            [
                self.two_days_ago.isoformat(),
                self.yesterday.isoformat(),
                self.today.isoformat(),
            ],
        )

    def test_rejects_invalid_start_date(self):
        with self.assertRaises(ValueError):
            self.get_report(
                "12-11-2026",
                self.today.isoformat(),
            )

    def test_rejects_invalid_end_date(self):
        with self.assertRaises(ValueError):
            self.get_report(
                self.today.isoformat(),
                "invalid-date",
            )

    def test_rejects_non_string_date(self):
        with self.assertRaises(ValueError):
            self.get_report(
                None,
                self.today.isoformat(),
            )

    def test_rejects_start_date_after_end_date(self):
        with self.assertRaises(ValueError):
            self.get_report(
                self.today.isoformat(),
                self.yesterday.isoformat(),
            )

    def test_allows_maximum_supported_date_range(self):
        start = self.today - timedelta(days=365)

        result = self.get_report(
            start.isoformat(),
            self.today.isoformat(),
        )

        self.assertEqual(result["day_count"], 366)

    def test_rejects_date_range_over_366_days(self):
        start = self.today - timedelta(days=366)

        with self.assertRaises(ValueError):
            self.get_report(
                start.isoformat(),
                self.today.isoformat(),
            )

    # --------------------------------------------------
    # Empty and populated reports
    # --------------------------------------------------

    def test_empty_date_range_report(self):
        result = self.get_report(
            self.yesterday.isoformat(),
            self.today.isoformat(),
        )

        self.assertEqual(result["day_count"], 2)
        self.assertEqual(result["total_logged_food_count"], 0)
        self.assertEqual(result["days_with_meals"], 0)
        self.assertEqual(result["days_without_meals"], 2)

        self.assertEqual(
            result["data_quality"]["days_without_meals"],
            2,
        )

        for trend in result["calorie_trends"]:
            self.assertEqual(
                trend["status"],
                "no_meals_logged",
            )
            self.assertIsNone(trend["consumed"])

        energy = result["nutrient_trends"]["Energy"]

        self.assertIsNone(energy["total"])
        self.assertFalse(energy["complete"])
        self.assertEqual(energy["logged_days"], 0)

    def test_report_counts_foods_across_multiple_days(self):
        self.add_meal(
            4,
            200,
            "lunch",
            self.yesterday.isoformat(),
        )

        self.add_meal(
            3,
            100,
            "breakfast",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.yesterday.isoformat(),
            self.today.isoformat(),
        )

        self.assertEqual(result["total_logged_food_count"], 2)
        self.assertEqual(result["days_with_meals"], 2)
        self.assertEqual(result["days_without_meals"], 0)

    def test_daily_reports_are_chronologically_ordered(self):
        self.add_meal(
            4,
            200,
            "lunch",
            self.today.isoformat(),
        )

        self.add_meal(
            3,
            100,
            "breakfast",
            self.two_days_ago.isoformat(),
        )

        result = self.get_report(
            self.two_days_ago.isoformat(),
            self.today.isoformat(),
        )

        self.assertEqual(
            [
                item["meal_date"]
                for item in result["daily_reports"]
            ],
            [
                self.two_days_ago.isoformat(),
                self.yesterday.isoformat(),
                self.today.isoformat(),
            ],
        )

    # --------------------------------------------------
    # Calorie trends
    # --------------------------------------------------

    def test_calorie_trends_include_daily_targets(self):
        self.add_meal(
            4,
            200,
            "lunch",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.today.isoformat(),
            self.today.isoformat(),
        )

        trend = result["calorie_trends"][0]

        self.assertEqual(
            trend["status"],
            "calculated",
        )
        self.assertEqual(trend["consumed"], 260.0)
        self.assertGreater(trend["daily_target"], 0)
        self.assertIsNotNone(trend["percentage_consumed"])

    def test_calorie_trends_preserve_empty_day_status(self):
        result = self.get_report(
            self.today.isoformat(),
            self.today.isoformat(),
        )

        trend = result["calorie_trends"][0]

        self.assertEqual(
            trend["status"],
            "no_meals_logged",
        )
        self.assertIsNone(trend["consumed"])
        self.assertIsNone(trend["percentage_consumed"])

    def test_calorie_trends_preserve_incomplete_energy_status(self):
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
            self.add_meal(
                3,
                100,
                "breakfast",
                self.today.isoformat(),
            )

            result = self.get_report(
                self.today.isoformat(),
                self.today.isoformat(),
            )

            trend = result["calorie_trends"][0]

            self.assertEqual(
                trend["status"],
                "incomplete_nutrient_data",
            )
            self.assertIsNone(trend["consumed"])
            self.assertIsNone(trend["percentage_consumed"])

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
    # Nutrient trends and aggregation
    # --------------------------------------------------

    def test_nutrient_trends_aggregate_complete_daily_values(self):
        self.add_meal(
            4,
            200,
            "lunch",
            self.yesterday.isoformat(),
        )

        self.add_meal(
            4,
            100,
            "dinner",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.yesterday.isoformat(),
            self.today.isoformat(),
        )

        energy = result["nutrient_trends"]["Energy"]

        self.assertTrue(energy["complete"])
        self.assertEqual(energy["total"], 390.0)
        self.assertEqual(energy["logged_days"], 2)
        self.assertEqual(energy["complete_logged_days"], 2)

    def test_nutrient_trends_keep_empty_days_distinct(self):
        self.add_meal(
            4,
            200,
            "lunch",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.yesterday.isoformat(),
            self.today.isoformat(),
        )

        energy = result["nutrient_trends"]["Energy"]

        self.assertEqual(energy["logged_days"], 1)
        self.assertEqual(len(energy["daily_values"]), 2)

        empty_day = energy["daily_values"][0]

        self.assertFalse(empty_day["has_logged_foods"])
        self.assertFalse(empty_day["complete"])
        self.assertIsNone(empty_day["total"])

    def test_incomplete_nutrient_makes_period_total_unavailable(self):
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
            self.add_meal(
                4,
                200,
                "lunch",
                self.yesterday.isoformat(),
            )

            self.add_meal(
                3,
                100,
                "breakfast",
                self.today.isoformat(),
            )

            result = self.get_report(
                self.yesterday.isoformat(),
                self.today.isoformat(),
            )

            energy = result["nutrient_trends"]["Energy"]

            self.assertFalse(energy["complete"])
            self.assertIsNone(energy["total"])
            self.assertEqual(energy["partial_total"], 260.0)
            self.assertEqual(energy["missing_food_count"], 1)
            self.assertEqual(energy["logged_days"], 2)
            self.assertEqual(energy["complete_logged_days"], 1)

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
    # Meal distribution
    # --------------------------------------------------

    def test_meal_distribution_counts_foods_by_meal_type(self):
        self.add_meal(
            3,
            100,
            "breakfast",
            self.today.isoformat(),
        )

        self.add_meal(
            4,
            200,
            "lunch",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.today.isoformat(),
            self.today.isoformat(),
        )

        distribution = result["meal_distribution"]

        self.assertEqual(
            distribution["breakfast"]["food_count"],
            1,
        )

        self.assertEqual(
            distribution["lunch"]["food_count"],
            1,
        )

        self.assertEqual(
            distribution["dinner"]["food_count"],
            0,
        )

        self.assertEqual(
            distribution["snack"]["food_count"],
            0,
        )

    def test_meal_distribution_preserves_energy_totals(self):
        self.add_meal(
            4,
            200,
            "lunch",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.today.isoformat(),
            self.today.isoformat(),
        )

        lunch = result["meal_distribution"]["lunch"]

        self.assertEqual(lunch["energy_total"], 260.0)
        self.assertTrue(lunch["energy_complete"])
        self.assertEqual(lunch["food_count"], 1)

    # --------------------------------------------------
    # Food-group trends
    # --------------------------------------------------

    def test_food_group_trends_match_daily_summaries(self):
        self.add_meal(
            4,
            200,
            "lunch",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.today.isoformat(),
            self.today.isoformat(),
        )

        daily_group = result["daily_reports"][0][
            "food_group_totals"
        ]["fruits_g"]

        trend_group = result["food_group_trends"]["fruits_g"]

        self.assertEqual(
            trend_group["daily_values"][0]["total"],
            daily_group["total"],
        )

        self.assertEqual(
            trend_group["daily_values"][0]["available"],
            daily_group["available"],
        )

    def test_food_group_trends_preserve_unavailable_measurements(self):
        result = self.get_report(
            self.today.isoformat(),
            self.today.isoformat(),
        )

        unsupported = result["daily_reports"][0][
            "food_group_totals"
        ]["unsaturated_fat_sources_g"]

        self.assertFalse(unsupported["available"])
        self.assertIsNone(unsupported["total"])

        # Unsupported measurements are not included as fabricated
        # zero-valued trend categories.
        self.assertNotIn(
            "unsaturated_fat_sources_g",
            result["food_group_trends"],
        )

    # --------------------------------------------------
    # Data quality
    # --------------------------------------------------

    def test_data_quality_counts_empty_and_populated_days(self):
        self.add_meal(
            4,
            200,
            "lunch",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.yesterday.isoformat(),
            self.today.isoformat(),
        )

        quality = result["data_quality"]

        self.assertEqual(quality["total_days"], 2)
        self.assertEqual(quality["days_with_meals"], 1)
        self.assertEqual(quality["days_without_meals"], 1)

    def test_data_quality_detects_incomplete_energy_data(self):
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
            self.add_meal(
                3,
                100,
                "breakfast",
                self.today.isoformat(),
            )

            result = self.get_report(
                self.today.isoformat(),
                self.today.isoformat(),
            )

            quality = result["data_quality"]

            self.assertEqual(
                quality["days_with_incomplete_energy"],
                1,
            )

            self.assertEqual(
                quality["days_with_incomplete_nutrients"],
                1,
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
    # Authentication and account isolation
    # --------------------------------------------------

    def test_invalid_user_id(self):
        with self.assertRaises(ValueError):
            self.report_service.get_date_range_report(
                0,
                self.today.isoformat(),
                self.today.isoformat(),
            )

    def test_report_rejects_another_users_id(self):
        other_user_id = self.create_test_profile(
            name="Another Report User"
        )

        with self.assertRaises(PermissionError):
            self.report_service.get_date_range_report(
                other_user_id,
                self.today.isoformat(),
                self.today.isoformat(),
            )

    def test_report_requires_authenticated_session(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.report_service.get_date_range_report(
                self.user_id,
                self.today.isoformat(),
                self.today.isoformat(),
            )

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

        self.add_meal(
            4,
            200,
            "lunch",
            self.today.isoformat(),
            user_id=other_user_id,
        )

        self.login_as(self.user_id)

        self.add_meal(
            3,
            100,
            "breakfast",
            self.today.isoformat(),
        )

        result = self.get_report(
            self.today.isoformat(),
            self.today.isoformat(),
        )

        self.assertEqual(result["user_id"], self.user_id)
        self.assertEqual(
            result["user_name"],
            "Nutrition Report Test",
        )
        self.assertEqual(result["total_logged_food_count"], 1)
        self.assertEqual(result["days_with_meals"], 1)

        self.assertEqual(
            result["daily_reports"][0]["food_count"],
            1,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
