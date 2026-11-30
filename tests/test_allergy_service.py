
import unittest
import sqlite3
import tempfile
from pathlib import Path

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.user_profile_service import UserProfileService
from src.nutrition_expert.services.allergy_service import AllergyService


class TestAllergyService(unittest.TestCase):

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
            Path(cls.temp_directory.name) / "allergy_test.db"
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

        self.profile_service = UserProfileService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.allergy_service = AllergyService(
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
                    "DELETE FROM user_allergies WHERE user_id = ?",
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

    def create_test_profile(self, name="Allergy Test User"):
        profile_data = self.profile_service._validate_profile_data({
            "name": name,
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
                profile = {"user_id": user_id}
            else:
                profile = dict(row)

        finally:
            connection.close()

        self.session_manager.login(profile)

    # --------------------------------------------------
    # Constructor validation
    # --------------------------------------------------

    def test_service_requires_session_manager(self):
        with self.assertRaisesRegex(ValueError, "SessionManager"):
            AllergyService(self.database)

    # --------------------------------------------------
    # Allergy registration
    # --------------------------------------------------

    def test_register_allergy(self):
        allergy_id = self.allergy_service.register_user_allergy(
            self.user_id,
            "Peanuts",
            "severe",
        )

        self.assertIsInstance(allergy_id, int)
        self.assertGreater(allergy_id, 0)

    def test_duplicate_allergy_rejected(self):
        self.allergy_service.register_user_allergy(
            self.user_id,
            "Peanuts",
            "severe",
        )

        with self.assertRaisesRegex(ValueError, "already registered"):
            self.allergy_service.register_user_allergy(
                self.user_id,
                "Peanuts",
                "moderate",
            )

    def test_invalid_severity_rejected(self):
        with self.assertRaises(ValueError):
            self.allergy_service.register_user_allergy(
                self.user_id,
                "Peanuts",
                "critical",
            )

    def test_unknown_allergen_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown allergen"):
            self.allergy_service.register_user_allergy(
                self.user_id,
                "Unknown Allergen",
                "moderate",
            )

    def test_nonexistent_user_rejected(self):
        self.login_as(999999)

        with self.assertRaisesRegex(ValueError, "does not exist"):
            self.allergy_service.register_user_allergy(
                999999,
                "Peanuts",
                "severe",
            )

    # --------------------------------------------------
    # User ID validation
    # --------------------------------------------------

    def test_invalid_user_ids_rejected(self):
        invalid_ids = [0, -1, True, "1", None]

        for invalid_id in invalid_ids:
            with self.subTest(user_id=invalid_id):

                with self.assertRaises(ValueError):
                    self.allergy_service.register_user_allergy(
                        invalid_id,
                        "Peanuts",
                        "moderate",
                    )

                with self.assertRaises(ValueError):
                    self.allergy_service.get_user_allergies(
                        invalid_id
                    )

                with self.assertRaises(ValueError):
                    self.allergy_service.remove_user_allergy(
                        invalid_id,
                        "Peanuts",
                    )

    # --------------------------------------------------
    # Authentication enforcement
    # --------------------------------------------------

    def test_registration_requires_authenticated_session(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.allergy_service.register_user_allergy(
                self.user_id,
                "Peanuts",
                "severe",
            )

    def test_retrieval_requires_authenticated_session(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.allergy_service.get_user_allergies(
                self.user_id
            )

    def test_removal_requires_authenticated_session(self):
        self.session_manager.logout()

        with self.assertRaises(RuntimeError):
            self.allergy_service.remove_user_allergy(
                self.user_id,
                "Peanuts",
            )

    # --------------------------------------------------
    # Allergy retrieval
    # --------------------------------------------------

    def test_get_user_allergies(self):
        self.allergy_service.register_user_allergy(
            self.user_id,
            "Peanuts",
            "severe",
        )

        self.allergy_service.register_user_allergy(
            self.user_id,
            "Milk",
            "moderate",
        )

        allergies = self.allergy_service.get_user_allergies(
            self.user_id
        )

        self.assertEqual(len(allergies), 2)

        allergen_names = {
            allergy["allergen_name"]
            for allergy in allergies
        }

        self.assertEqual(allergen_names, {"Peanuts", "Milk"})

    def test_get_allergies_for_user_without_allergies(self):
        allergies = self.allergy_service.get_user_allergies(
            self.user_id
        )

        self.assertEqual(allergies, [])

    # --------------------------------------------------
    # Allergy removal
    # --------------------------------------------------

    def test_remove_user_allergy(self):
        self.allergy_service.register_user_allergy(
            self.user_id,
            "Peanuts",
            "severe",
        )

        removed = self.allergy_service.remove_user_allergy(
            self.user_id,
            "Peanuts",
        )

        self.assertTrue(removed)

        allergies = self.allergy_service.get_user_allergies(
            self.user_id
        )

        self.assertEqual(allergies, [])

    def test_remove_nonexistent_allergy(self):
        removed = self.allergy_service.remove_user_allergy(
            self.user_id,
            "Peanuts",
        )

        self.assertFalse(removed)

    def test_allergen_name_is_case_insensitive(self):
        self.allergy_service.register_user_allergy(
            self.user_id,
            "  peanuts  ",
            "SEVERE",
        )

        allergies = self.allergy_service.get_user_allergies(
            self.user_id
        )

        self.assertEqual(len(allergies), 1)
        self.assertEqual(allergies[0]["severity"], "severe")

        removed = self.allergy_service.remove_user_allergy(
            self.user_id,
            "PEANUTS",
        )

        self.assertTrue(removed)

    # --------------------------------------------------
    # Account isolation
    # --------------------------------------------------

    def test_another_user_cannot_register_allergy(self):
        user_b = self.create_test_profile("User B")

        with self.assertRaises(PermissionError):
            self.allergy_service.register_user_allergy(
                user_b,
                "Milk",
                "moderate",
            )

        self.login_as(user_b)

        self.assertEqual(
            self.allergy_service.get_user_allergies(user_b),
            [],
        )

    def test_another_user_cannot_retrieve_allergies(self):
        user_b = self.create_test_profile("User B")

        self.login_as(user_b)

        self.allergy_service.register_user_allergy(
            user_b,
            "Milk",
            "moderate",
        )

        self.login_as(self.user_id)

        with self.assertRaises(PermissionError):
            self.allergy_service.get_user_allergies(user_b)

    def test_another_user_cannot_remove_allergy(self):
        user_b = self.create_test_profile("User B")

        self.login_as(user_b)

        self.allergy_service.register_user_allergy(
            user_b,
            "Milk",
            "moderate",
        )

        self.login_as(self.user_id)

        with self.assertRaises(PermissionError):
            self.allergy_service.remove_user_allergy(
                user_b,
                "Milk",
            )

        self.login_as(user_b)

        allergies = self.allergy_service.get_user_allergies(user_b)

        self.assertEqual(len(allergies), 1)
        self.assertEqual(
            allergies[0]["allergen_name"],
            "Milk",
        )

    def test_allergies_are_isolated_between_users(self):
        user_b = self.create_test_profile("User B")

        self.allergy_service.register_user_allergy(
            self.user_id,
            "Peanuts",
            "severe",
        )

        self.login_as(user_b)

        self.allergy_service.register_user_allergy(
            user_b,
            "Milk",
            "moderate",
        )

        allergies_b = self.allergy_service.get_user_allergies(
            user_b
        )

        self.assertEqual(
            {item["allergen_name"] for item in allergies_b},
            {"Milk"},
        )

        self.login_as(self.user_id)

        allergies_a = self.allergy_service.get_user_allergies(
            self.user_id
        )

        self.assertEqual(
            {item["allergen_name"] for item in allergies_a},
            {"Peanuts"},
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
