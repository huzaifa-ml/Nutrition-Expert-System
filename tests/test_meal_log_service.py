
import unittest
import sqlite3
import tempfile
from pathlib import Path
from datetime import date

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.database.food_catalog_sync import (
    sync_complete_food_catalog,
)
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)
from src.nutrition_expert.services.meal_log_service import MealLogService


class TestMealLogService(unittest.TestCase):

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
            Path(cls.temp_directory.name) / "meal_log_test.db"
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

        cls.database = DatabaseManager(temporary_database_path)

    @classmethod
    def tearDownClass(cls):
        cls.temp_directory.cleanup()

    def setUp(self):
        self.session_manager = SessionManager()

        self.profiles = UserProfileService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.meals = MealLogService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.created_user_ids = []
        self.meal_id = None
        self.other_user_id = None

        self.user_id = self.create_test_profile(
            name="Meal Test User",
            age=25,
            sex="male",
            height_cm=175,
            weight_kg=70,
            activity_level="moderate",
            goal="maintenance",
        )

        self.login_as(self.user_id)

        connection = self.database.get_connection()

        try:
            food = connection.execute(
                """
                SELECT food_id
                FROM foods
                WHERE name = ?
                  AND is_active = 1
                """,
                ("Bananas, raw",),
            ).fetchone()

            if food is None:
                self.fail("Required test food was not found in test database.")

            self.food_id = food["food_id"]

        finally:
            connection.close()

    def tearDown(self):
        self.session_manager.logout()

        connection = self.database.get_connection()

        try:
            connection.execute("BEGIN")

            for user_id in self.created_user_ids:
                connection.execute(
                    """
                    DELETE FROM meal_logs
                    WHERE user_id = ?
                    """,
                    (user_id,),
                )

                connection.execute(
                    """
                    DELETE FROM recommendations
                    WHERE user_id = ?
                    """,
                    (user_id,),
                )

                connection.execute(
                    """
                    DELETE FROM user_profiles
                    WHERE user_id = ?
                    """,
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
        name,
        age,
        sex,
        height_cm,
        weight_kg,
        activity_level,
        goal,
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

        connection = self.database.get_connection()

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

        connection = self.database.get_connection()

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

    def create_test_meal(self):
        self.meal_id = self.meals.create_meal_log(
            user_id=self.user_id,
            food_id=self.food_id,
            quantity_grams=150,
            meal_type="breakfast",
            meal_date=date.today().isoformat(),
        )

        return self.meal_id

    def create_other_user(self):
        self.other_user_id = self.create_test_profile(
            name="Another Meal Test User",
            age=30,
            sex="female",
            height_cm=165,
            weight_kg=60,
            activity_level="light",
            goal="maintenance",
        )

        return self.other_user_id

    # --------------------------------------------------
    # Constructor
    # --------------------------------------------------

    def test_service_requires_session_manager(self):
        with self.assertRaises(ValueError):
            MealLogService(database_manager=self.database)

    # --------------------------------------------------
    # Meal creation and retrieval
    # --------------------------------------------------

    def test_create_meal_log(self):
        meal_id = self.create_test_meal()

        self.assertIsInstance(meal_id, int)
        self.assertGreater(meal_id, 0)

    def test_previously_inactive_reference_food_can_be_logged(self):
        # Exercise the same idempotent catalogue migration used for existing
        # installations, isolated to this test's temporary database copy.
        sync_complete_food_catalog(self.database)
        connection = self.database.get_connection()
        try:
            food = connection.execute(
                """
                SELECT food_id
                FROM foods
                WHERE name = ? AND is_active = 1
                """,
                ("Chicken breast, meat only, cooked, roasted",),
            ).fetchone()
        finally:
            connection.close()

        self.assertIsNotNone(food)
        meal_id = self.meals.create_meal_log(
            user_id=self.user_id,
            food_id=food["food_id"],
            quantity_grams=120,
            meal_type="lunch",
            meal_date=date.today().isoformat(),
        )
        records = self.meals.get_user_meal_logs(self.user_id)
        self.assertGreater(meal_id, 0)
        self.assertEqual(records[0]["food_name"], "Chicken breast, meat only, cooked, roasted")

    def test_get_user_meal_logs(self):
        self.create_test_meal()

        records = self.meals.get_user_meal_logs(self.user_id)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["food_name"], "Bananas, raw")
        self.assertEqual(records[0]["quantity_grams"], 150)

    def test_get_meal_logs_by_date(self):
        self.create_test_meal()

        records = self.meals.get_user_meal_logs(
            self.user_id,
            date.today().isoformat(),
        )

        self.assertEqual(len(records), 1)

    # --------------------------------------------------
    # Meal updates and deletion
    # --------------------------------------------------

    def test_update_meal_log(self):
        meal_id = self.create_test_meal()

        result = self.meals.update_meal_log(
            self.user_id,
            meal_id,
            quantity_grams=200,
            meal_type="lunch",
        )

        self.assertTrue(result)

        records = self.meals.get_user_meal_logs(self.user_id)

        self.assertEqual(records[0]["quantity_grams"], 200)
        self.assertEqual(records[0]["meal_type"], "lunch")

    def test_delete_meal_log(self):
        meal_id = self.create_test_meal()

        result = self.meals.delete_meal_log(
            self.user_id,
            meal_id,
        )

        self.assertTrue(result)
        self.meal_id = None

        records = self.meals.get_user_meal_logs(self.user_id)

        self.assertEqual(records, [])

    # --------------------------------------------------
    # Cross-account security
    # --------------------------------------------------

    def test_other_user_cannot_update_meal(self):
        meal_id = self.create_test_meal()
        other_user_id = self.create_other_user()

        self.login_as(other_user_id)

        result = self.meals.update_meal_log(
            other_user_id,
            meal_id,
            quantity_grams=999,
        )

        self.assertFalse(result)

        self.login_as(self.user_id)

        records = self.meals.get_user_meal_logs(self.user_id)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["quantity_grams"], 150)

    def test_other_user_cannot_delete_meal(self):
        meal_id = self.create_test_meal()
        other_user_id = self.create_other_user()

        self.login_as(other_user_id)

        result = self.meals.delete_meal_log(
            other_user_id,
            meal_id,
        )

        self.assertFalse(result)

        self.login_as(self.user_id)

        records = self.meals.get_user_meal_logs(self.user_id)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["meal_id"], meal_id)

    def test_create_rejects_another_users_id(self):
        other_user_id = self.create_other_user()

        with self.assertRaises(PermissionError):
            self.meals.create_meal_log(
                other_user_id,
                self.food_id,
                100,
                "breakfast",
                date.today().isoformat(),
            )

    def test_get_rejects_another_users_id(self):
        other_user_id = self.create_other_user()

        with self.assertRaises(PermissionError):
            self.meals.get_user_meal_logs(other_user_id)

    def test_update_rejects_another_users_id(self):
        other_user_id = self.create_other_user()

        with self.assertRaises(PermissionError):
            self.meals.update_meal_log(
                other_user_id,
                999999,
                quantity_grams=200,
            )

    def test_delete_rejects_another_users_id(self):
        other_user_id = self.create_other_user()

        with self.assertRaises(PermissionError):
            self.meals.delete_meal_log(
                other_user_id,
                999999,
            )

    # --------------------------------------------------
    # Authentication requirements
    # --------------------------------------------------

    def test_meal_operations_require_authentication(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.meals.get_user_meal_logs(self.user_id)

        with self.assertRaises(RuntimeError):
            self.meals.create_meal_log(
                self.user_id,
                self.food_id,
                100,
                "breakfast",
                date.today().isoformat(),
            )

        with self.assertRaises(RuntimeError):
            self.meals.update_meal_log(
                self.user_id,
                999999,
                quantity_grams=200,
            )

        with self.assertRaises(RuntimeError):
            self.meals.delete_meal_log(
                self.user_id,
                999999,
            )

    # --------------------------------------------------
    # Input validation
    # --------------------------------------------------

    def test_invalid_quantity(self):
        invalid_values = [
            0,
            -10,
            float("nan"),
            float("inf"),
            True,
        ]

        for value in invalid_values:
            with self.subTest(quantity=value):
                with self.assertRaises(ValueError):
                    self.meals.create_meal_log(
                        self.user_id,
                        self.food_id,
                        value,
                        "breakfast",
                        date.today().isoformat(),
                    )

    def test_invalid_meal_type(self):
        with self.assertRaises(ValueError):
            self.meals.create_meal_log(
                self.user_id,
                self.food_id,
                100,
                "brunch",
                date.today().isoformat(),
            )

    def test_invalid_meal_date(self):
        with self.assertRaises(ValueError):
            self.meals.create_meal_log(
                self.user_id,
                self.food_id,
                100,
                "breakfast",
                "08-11-2026",
            )

    # --------------------------------------------------
    # Nonexistent records
    # --------------------------------------------------

    def test_nonexistent_user(self):
        self.login_as_nonexistent_user(999999)

        with self.assertRaises(ValueError):
            self.meals.create_meal_log(
                999999,
                self.food_id,
                100,
                "breakfast",
                date.today().isoformat(),
            )

    def login_as_nonexistent_user(self, user_id):
        self.session_manager.logout()

        self.session_manager.login({
            "user_id": user_id,
            "name": "Missing Test Profile",
        })

    def test_nonexistent_food(self):
        with self.assertRaises(ValueError):
            self.meals.create_meal_log(
                self.user_id,
                999999,
                100,
                "breakfast",
                date.today().isoformat(),
            )

    def test_update_nonexistent_meal(self):
        result = self.meals.update_meal_log(
            self.user_id,
            999999,
            quantity_grams=200,
        )

        self.assertFalse(result)

    def test_delete_nonexistent_meal(self):
        result = self.meals.delete_meal_log(
            self.user_id,
            999999,
        )

        self.assertFalse(result)

    def test_update_without_fields(self):
        with self.assertRaises(ValueError):
            self.meals.update_meal_log(
                self.user_id,
                999999,
            )

    # --------------------------------------------------
    # User ID validation
    # --------------------------------------------------

    def test_invalid_user_id(self):
        for user_id in [0, -1, True, "1"]:
            with self.subTest(user_id=user_id):
                with self.assertRaises(ValueError):
                    self.meals.get_user_meal_logs(user_id)

    def test_invalid_user_id_for_update(self):
        for user_id in [0, -1, True, "1"]:
            with self.subTest(user_id=user_id):
                with self.assertRaises(ValueError):
                    self.meals.update_meal_log(
                        user_id,
                        999999,
                        quantity_grams=200,
                    )

    def test_invalid_user_id_for_delete(self):
        for user_id in [0, -1, True, "1"]:
            with self.subTest(user_id=user_id):
                with self.assertRaises(ValueError):
                    self.meals.delete_meal_log(
                        user_id,
                        999999,
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
