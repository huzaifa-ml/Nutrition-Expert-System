
import unittest
import sqlite3
import tempfile
from pathlib import Path

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.services.user_profile_service import UserProfileService
from src.nutrition_expert.services.dietary_preference_service import (
    DietaryPreferenceService,
)


class TestDietaryPreferenceService(unittest.TestCase):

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
            Path(cls.temp_directory.name) / "dietary_preference_test.db"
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

        self.profile_service = UserProfileService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.preference_service = DietaryPreferenceService(
            self.database,
            self.session_manager,
        )

        self.created_user_ids = []

        self.user_id = self.create_test_profile()
        self.login_as(self.user_id)

    def tearDown(self):
        self.session_manager.logout()

        connection = self.database.get_connection()

        try:
            connection.execute("BEGIN")

            for user_id in self.created_user_ids:
                connection.execute(
                    """
                    DELETE FROM user_dietary_preferences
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

    def create_test_profile(self):
        profile_data = self.profile_service._validate_profile_data({
            "name": "Dietary Preference Test User",
            "age": 25,
            "sex": "male",
            "height_cm": 175,
            "weight_kg": 70,
            "activity_level": "moderate",
            "goal": "maintenance",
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
        """Switch the authenticated test user."""

        if self.session_manager.is_authenticated():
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
                raise ValueError(
                    f"Test profile with ID {user_id} does not exist."
                )

            profile = dict(row)

        finally:
            connection.close()

        self.session_manager.login(profile)

    # --------------------------------------------------
    # Constructor and authentication
    # --------------------------------------------------

    def test_constructor_requires_session_manager(self):
        with self.assertRaises(ValueError):
            DietaryPreferenceService(self.database)

    def test_operations_require_authenticated_session(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.preference_service.register_preference(
                self.user_id,
                "diet_type",
                "vegetarian",
            )

        with self.assertRaises(RuntimeError):
            self.preference_service.get_user_preferences(
                self.user_id
            )

        with self.assertRaises(RuntimeError):
            self.preference_service.remove_preference(
                self.user_id,
                "diet_type",
                "vegetarian",
            )

    # --------------------------------------------------
    # Registration
    # --------------------------------------------------

    def test_register_diet_type(self):
        preference_id = self.preference_service.register_preference(
            self.user_id,
            "diet_type",
            "vegetarian",
        )

        self.assertIsInstance(preference_id, int)
        self.assertGreater(preference_id, 0)

    def test_register_food_restriction(self):
        preference_id = self.preference_service.register_preference(
            self.user_id,
            "food_restriction",
            "gluten_free",
        )

        self.assertIsInstance(preference_id, int)
        self.assertGreater(preference_id, 0)

    def test_register_food_preference(self):
        preference_id = self.preference_service.register_preference(
            self.user_id,
            "food_preference",
            "high_protein",
        )

        self.assertIsInstance(preference_id, int)
        self.assertGreater(preference_id, 0)

    def test_invalid_preference_type_rejected(self):
        with self.assertRaises(ValueError):
            self.preference_service.register_preference(
                self.user_id,
                "invalid_type",
                "value",
            )

    def test_invalid_diet_type_rejected(self):
        with self.assertRaises(ValueError):
            self.preference_service.register_preference(
                self.user_id,
                "diet_type",
                "vegan",
            )

    def test_empty_preference_value_rejected(self):
        with self.assertRaises(ValueError):
            self.preference_service.register_preference(
                self.user_id,
                "food_preference",
                "   ",
            )

    def test_non_string_values_rejected(self):
        with self.assertRaises(ValueError):
            self.preference_service.register_preference(
                self.user_id,
                123,
                "vegetarian",
            )

        with self.assertRaises(ValueError):
            self.preference_service.register_preference(
                self.user_id,
                "diet_type",
                123,
            )

    def test_nonexistent_user_rejected(self):
        with self.assertRaises(PermissionError):
            self.preference_service.register_preference(
                999999,
                "diet_type",
                "vegetarian",
            )

    # --------------------------------------------------
    # User ID validation
    # --------------------------------------------------

    def test_invalid_user_ids_rejected(self):
        invalid_ids = [0, -1, True, "1", None]

        for invalid_id in invalid_ids:
            with self.subTest(user_id=invalid_id):

                with self.assertRaises(ValueError):
                    self.preference_service.register_preference(
                        invalid_id,
                        "diet_type",
                        "vegetarian",
                    )

                with self.assertRaises(ValueError):
                    self.preference_service.get_user_preferences(
                        invalid_id
                    )

                with self.assertRaises(ValueError):
                    self.preference_service.remove_preference(
                        invalid_id,
                        "diet_type",
                        "vegetarian",
                    )

    # --------------------------------------------------
    # Diet type replacement
    # --------------------------------------------------

    def test_diet_type_replacement(self):
        self.preference_service.register_preference(
            self.user_id,
            "diet_type",
            "vegetarian",
        )

        self.preference_service.register_preference(
            self.user_id,
            "diet_type",
            "non_vegetarian",
        )

        preferences = self.preference_service.get_user_preferences(
            self.user_id
        )

        diet_types = [
            preference["preference_value"]
            for preference in preferences
            if preference["preference_type"] == "diet_type"
        ]

        self.assertEqual(diet_types, ["non_vegetarian"])

    def test_diet_type_replacement_preserves_other_preferences(self):
        self.preference_service.register_preference(
            self.user_id,
            "diet_type",
            "vegetarian",
        )

        self.preference_service.register_preference(
            self.user_id,
            "food_restriction",
            "gluten_free",
        )

        self.preference_service.register_preference(
            self.user_id,
            "diet_type",
            "non_vegetarian",
        )

        preferences = self.preference_service.get_user_preferences(
            self.user_id
        )

        preference_pairs = {
            (item["preference_type"], item["preference_value"])
            for item in preferences
        }

        self.assertEqual(
            preference_pairs,
            {
                ("diet_type", "non_vegetarian"),
                ("food_restriction", "gluten_free"),
            },
        )

    def test_diet_type_replacement_rolls_back_on_insert_failure(self):
        self.preference_service.register_preference(
            self.user_id,
            "diet_type",
            "vegetarian",
        )

        connection = self.database.get_connection()

        try:
            connection.execute("""
                CREATE TRIGGER fail_diet_preference_insert
                BEFORE INSERT ON user_dietary_preferences
                WHEN NEW.preference_type = 'diet_type'
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated insertion failure');
                END
            """)
            connection.commit()

        finally:
            connection.close()

        try:
            with self.assertRaises(sqlite3.IntegrityError):
                self.preference_service.register_preference(
                    self.user_id,
                    "diet_type",
                    "non_vegetarian",
                )

        finally:
            connection = self.database.get_connection()

            try:
                connection.execute(
                    "DROP TRIGGER IF EXISTS fail_diet_preference_insert"
                )
                connection.commit()

            finally:
                connection.close()

        preferences = self.preference_service.get_user_preferences(
            self.user_id
        )

        diet_types = [
            item["preference_value"]
            for item in preferences
            if item["preference_type"] == "diet_type"
        ]

        self.assertEqual(diet_types, ["vegetarian"])

    # --------------------------------------------------
    # Duplicate prevention
    # --------------------------------------------------

    def test_duplicate_preference_rejected(self):
        self.preference_service.register_preference(
            self.user_id,
            "food_restriction",
            "gluten_free",
        )

        connection = self.database.get_connection()

        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO user_dietary_preferences (
                        user_id,
                        preference_type,
                        preference_value
                    )
                    VALUES (?, ?, ?)
                    """,
                    (
                        self.user_id,
                        "food_restriction",
                        "gluten_free",
                    ),
                )

                connection.commit()

        finally:
            connection.close()

    def test_database_rejects_multiple_diet_types(self):
        self.preference_service.register_preference(
            self.user_id,
            "diet_type",
            "vegetarian",
        )

        connection = self.database.get_connection()

        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO user_dietary_preferences (
                        user_id,
                        preference_type,
                        preference_value
                    )
                    VALUES (?, ?, ?)
                    """,
                    (
                        self.user_id,
                        "diet_type",
                        "non_vegetarian",
                    ),
                )

                connection.commit()

        finally:
            connection.close()

    # --------------------------------------------------
    # Retrieval
    # --------------------------------------------------

    def test_get_user_preferences(self):
        self.preference_service.register_preference(
            self.user_id,
            "diet_type",
            "vegetarian",
        )

        self.preference_service.register_preference(
            self.user_id,
            "food_restriction",
            "gluten_free",
        )

        preferences = self.preference_service.get_user_preferences(
            self.user_id
        )

        self.assertEqual(len(preferences), 2)

    def test_get_preferences_for_user_without_preferences(self):
        preferences = self.preference_service.get_user_preferences(
            self.user_id
        )

        self.assertEqual(preferences, [])

    # --------------------------------------------------
    # Removal
    # --------------------------------------------------

    def test_remove_preference(self):
        self.preference_service.register_preference(
            self.user_id,
            "food_restriction",
            "gluten_free",
        )

        removed = self.preference_service.remove_preference(
            self.user_id,
            "food_restriction",
            "gluten_free",
        )

        self.assertTrue(removed)

        preferences = self.preference_service.get_user_preferences(
            self.user_id
        )

        self.assertEqual(preferences, [])

    def test_remove_nonexistent_preference(self):
        removed = self.preference_service.remove_preference(
            self.user_id,
            "food_restriction",
            "gluten_free",
        )

        self.assertFalse(removed)

    def test_remove_preference_with_invalid_type_rejected(self):
        with self.assertRaises(ValueError):
            self.preference_service.remove_preference(
                self.user_id,
                "invalid_type",
                "value",
            )

    # --------------------------------------------------
    # Account isolation
    # --------------------------------------------------

    def test_preferences_are_isolated_between_users(self):
        user_a = self.user_id
        user_b = self.create_test_profile()

        self.preference_service.register_preference(
            user_a,
            "diet_type",
            "vegetarian",
        )

        self.login_as(user_b)

        self.preference_service.register_preference(
            user_b,
            "diet_type",
            "non_vegetarian",
        )

        preferences_b = self.preference_service.get_user_preferences(
            user_b
        )

        values_b = {
            item["preference_value"]
            for item in preferences_b
        }

        self.assertEqual(values_b, {"non_vegetarian"})

        self.login_as(user_a)

        preferences_a = self.preference_service.get_user_preferences(
            user_a
        )

        values_a = {
            item["preference_value"]
            for item in preferences_a
        }

        self.assertEqual(values_a, {"vegetarian"})

    def test_user_cannot_register_another_users_preference(self):
        user_b = self.create_test_profile()

        with self.assertRaises(PermissionError):
            self.preference_service.register_preference(
                user_b,
                "diet_type",
                "non_vegetarian",
            )

    def test_user_cannot_retrieve_another_users_preferences(self):
        user_b = self.create_test_profile()

        with self.assertRaises(PermissionError):
            self.preference_service.get_user_preferences(user_b)

    def test_user_cannot_remove_another_users_preference(self):
        user_a = self.user_id
        user_b = self.create_test_profile()

        self.login_as(user_b)

        self.preference_service.register_preference(
            user_b,
            "food_restriction",
            "gluten_free",
        )

        self.login_as(user_a)

        with self.assertRaises(PermissionError):
            self.preference_service.remove_preference(
                user_b,
                "food_restriction",
                "gluten_free",
            )

        self.login_as(user_b)

        preferences_b = self.preference_service.get_user_preferences(
            user_b
        )

        self.assertEqual(len(preferences_b), 1)
        self.assertEqual(
            preferences_b[0]["preference_value"],
            "gluten_free",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
