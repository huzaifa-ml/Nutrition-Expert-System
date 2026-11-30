
import unittest
import sqlite3
import tempfile
from pathlib import Path

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)


class TestUserProfileService(unittest.TestCase):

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
            Path(cls.temp_directory.name) / "user_profile_test.db"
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
        self.database = self.__class__.database
        self.session_manager = SessionManager()

        self.service = UserProfileService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.created_user_ids = []

        self.user_id = self.create_test_profile()

        self.session_manager.login({
            "user_id": self.user_id,
            "name": "Profile Test User",
        })

    def tearDown(self):
        self.session_manager.logout()

        connection = self.database.get_connection()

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
    # Test fixture
    # --------------------------------------------------

    def create_test_profile(self, **overrides):
        profile = {
            "name": "Profile Test User",
            "age": 25,
            "sex": "male",
            "height_cm": 175,
            "weight_kg": 70,
            "activity_level": "moderate",
            "goal": "maintenance",
        }

        profile.update(overrides)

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
                    profile["name"],
                    profile["age"],
                    profile["sex"],
                    profile["height_cm"],
                    profile["weight_kg"],
                    profile["activity_level"],
                    profile["goal"],
                ),
            )

            connection.commit()

            user_id = cursor.lastrowid
            self.created_user_ids.append(user_id)

            return user_id

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    # --------------------------------------------------
    # Authentication requirements
    # --------------------------------------------------

    def test_profile_service_requires_session(self):
        service = UserProfileService(
            database_manager=self.database,
        )

        with self.assertRaises(RuntimeError):
            service.get_profile(self.user_id)

    def test_get_profile_requires_authenticated_user(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.service.get_profile(self.user_id)

    def test_update_profile_requires_authenticated_user(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.service.update_profile(
                self.user_id,
                weight_kg=75,
            )

    # --------------------------------------------------
    # Profile retrieval
    # --------------------------------------------------

    def test_get_own_profile_successfully(self):
        profile = self.service.get_profile(self.user_id)

        self.assertIsInstance(profile, dict)
        self.assertEqual(profile["user_id"], self.user_id)
        self.assertEqual(profile["name"], "Profile Test User")
        self.assertEqual(profile["age"], 25)
        self.assertEqual(profile["sex"], "male")

    def test_get_nonexistent_profile(self):
        nonexistent_user_id = 999999

        self.session_manager.logout()

        self.session_manager.login({
            "user_id": nonexistent_user_id,
            "name": "Nonexistent User",
        })

        profile = self.service.get_profile(nonexistent_user_id)

        self.assertIsNone(profile)

    def test_get_profile_rejects_invalid_user_ids(self):
        invalid_ids = [
            0,
            -1,
            True,
            False,
            "1",
            None,
            1.5,
        ]

        for user_id in invalid_ids:
            with self.subTest(user_id=user_id):
                with self.assertRaises(ValueError):
                    self.service.get_profile(user_id)

    def test_user_cannot_access_another_users_profile(self):
        another_user_id = self.create_test_profile(
            name="Another User",
        )

        with self.assertRaises(PermissionError):
            self.service.get_profile(another_user_id)

    # --------------------------------------------------
    # Profile updates
    # --------------------------------------------------

    def test_update_own_profile_successfully(self):
        result = self.service.update_profile(
            self.user_id,
            weight_kg=75,
            goal="weight_gain",
        )

        profile = self.service.get_profile(self.user_id)

        self.assertTrue(result)
        self.assertEqual(profile["weight_kg"], 75)
        self.assertEqual(profile["goal"], "weight_gain")

    def test_update_profile_preserves_unchanged_fields(self):
        self.service.update_profile(
            self.user_id,
            weight_kg=75,
        )

        profile = self.service.get_profile(self.user_id)

        self.assertEqual(profile["name"], "Profile Test User")
        self.assertEqual(profile["age"], 25)
        self.assertEqual(profile["height_cm"], 175)
        self.assertEqual(profile["sex"], "male")
        self.assertEqual(profile["goal"], "maintenance")

    def test_update_nonexistent_profile(self):
        nonexistent_user_id = 999999

        self.session_manager.logout()

        self.session_manager.login({
            "user_id": nonexistent_user_id,
            "name": "Nonexistent User",
        })

        result = self.service.update_profile(
            nonexistent_user_id,
            weight_kg=75,
        )

        self.assertFalse(result)

    def test_update_profile_rejects_invalid_user_id(self):
        with self.assertRaises(ValueError):
            self.service.update_profile(
                -1,
                weight_kg=75,
            )

    def test_update_profile_rejects_empty_updates(self):
        with self.assertRaises(ValueError):
            self.service.update_profile(self.user_id)

    def test_update_profile_rejects_invalid_fields(self):
        with self.assertRaises(ValueError):
            self.service.update_profile(
                self.user_id,
                password="secret",
            )

    def test_user_cannot_update_another_users_profile(self):
        another_user_id = self.create_test_profile(
            name="Another User",
        )

        with self.assertRaises(PermissionError):
            self.service.update_profile(
                another_user_id,
                weight_kg=80,
            )

        connection = self.database.get_connection()

        try:
            profile = connection.execute(
                """
                SELECT weight_kg
                FROM user_profiles
                WHERE user_id = ?
                """,
                (another_user_id,),
            ).fetchone()

            self.assertEqual(profile["weight_kg"], 70)

        finally:
            connection.close()

    # --------------------------------------------------
    # Input validation
    # --------------------------------------------------

    def test_rejects_invalid_age(self):
        invalid_ages = [
            17,
            61,
            True,
            25.5,
        ]

        for age in invalid_ages:
            with self.subTest(age=age):
                with self.assertRaises(ValueError):
                    self.service._validate_profile_data({
                        "name": "Test User",
                        "age": age,
                        "sex": "male",
                        "height_cm": 175,
                        "weight_kg": 70,
                        "activity_level": "moderate",
                        "goal": "maintenance",
                    })

    def test_rejects_invalid_height_and_weight(self):
        invalid_values = [
            0,
            -1,
            float("inf"),
            float("-inf"),
            float("nan"),
            True,
            False,
        ]

        for value in invalid_values:
            with self.subTest(value=value):

                with self.assertRaises(ValueError):
                    self.service._validate_profile_data({
                        "name": "Test User",
                        "age": 25,
                        "sex": "male",
                        "height_cm": value,
                        "weight_kg": 70,
                        "activity_level": "moderate",
                        "goal": "maintenance",
                    })

                with self.assertRaises(ValueError):
                    self.service._validate_profile_data({
                        "name": "Test User",
                        "age": 25,
                        "sex": "male",
                        "height_cm": 175,
                        "weight_kg": value,
                        "activity_level": "moderate",
                        "goal": "maintenance",
                    })

    def test_rejects_invalid_sex(self):
        with self.assertRaises(ValueError):
            self.service.update_profile(
                self.user_id,
                sex="other",
            )

    def test_rejects_invalid_activity_level(self):
        with self.assertRaises(ValueError):
            self.service.update_profile(
                self.user_id,
                activity_level="invalid",
            )

    def test_rejects_invalid_goal(self):
        with self.assertRaises(ValueError):
            self.service.update_profile(
                self.user_id,
                goal="invalid",
            )

    def test_rejects_empty_name(self):
        with self.assertRaises(ValueError):
            self.service.update_profile(
                self.user_id,
                name="   ",
            )

    def test_normalizes_profile_text(self):
        self.service.update_profile(
            self.user_id,
            name="  Huzaifa  ",
            sex=" MALE ",
            activity_level=" MODERATE ",
            goal=" MAINTENANCE ",
        )

        profile = self.service.get_profile(self.user_id)

        self.assertEqual(profile["name"], "Huzaifa")
        self.assertEqual(profile["sex"], "male")
        self.assertEqual(profile["activity_level"], "moderate")
        self.assertEqual(profile["goal"], "maintenance")


if __name__ == "__main__":
    unittest.main(verbosity=2)
