
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.food_recommendation_service import (
    FoodRecommendationService,
)
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)


class TestFoodRecommendationService(unittest.TestCase):

    def setUp(self):
        # Create an isolated copy of the application database.
        # Test fixtures must never modify the actual application database.
        self.temp_directory = tempfile.TemporaryDirectory()

        self.test_database_path = (
            Path(self.temp_directory.name) / "nutrition_test.db"
        )

        source_database = DatabaseManager()
        source_path = Path(source_database.database_path)

        if source_path.exists() and source_path.stat().st_size > 0:
            source_connection = sqlite3.connect(
                str(source_path),
                timeout=30,
            )

            destination_connection = sqlite3.connect(
                str(self.test_database_path),
                timeout=30,
            )

            try:
                source_connection.backup(destination_connection)

            finally:
                destination_connection.close()
                source_connection.close()

        self.database = DatabaseManager(self.test_database_path)

        # Create missing tables or apply any pending migrations.
        self.database.initialize_database()

        self._install_test_halal_assessments()

        self.session_manager = SessionManager()

        self.profile_service = UserProfileService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.service = FoodRecommendationService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.created_user_ids = []

    def _install_test_halal_assessments(self):
        """
        Add synthetic halal verification records to the isolated database.

        These records exist only for automated testing. They are not genuine
        halal certifications or real-world evidence.

        No allergen-free assessments are created because these recommendation
        tests do not register user allergies.
        """

        connection = self.database.get_connection()

        try:
            with connection:

                foods = connection.execute(
                    """
                    SELECT food_id
                    FROM foods
                    WHERE is_active = 1
                    """
                ).fetchall()

                if not foods:
                    return

                source = connection.execute(
                    """
                    SELECT source_id
                    FROM sources
                    WHERE organization = ?
                      AND title = ?
                    """,
                    (
                        "Automated Test Fixtures",
                        "Synthetic Halal Verification Records",
                    ),
                ).fetchone()

                if source is None:
                    cursor = connection.execute(
                        """
                        INSERT INTO sources (
                            organization,
                            title,
                            url,
                            accessed_date
                        )
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            "Automated Test Fixtures",
                            "Synthetic Halal Verification Records",
                            "https://example.invalid/test-fixtures",
                            "2026-11-10",
                        ),
                    )

                    source_id = cursor.lastrowid

                else:
                    source_id = source["source_id"]

                # Every active food receives a synthetic test-only record.
                # This allows recommendation tests to exercise ranking,
                # serving-size calculations, and goal-based behavior.
                connection.executemany(
                    """
                    INSERT INTO food_halal_assessments (
                        food_id,
                        status,
                        source_id,
                        reviewed_at,
                        notes
                    )
                    VALUES (?, 'verified_halal', ?, ?, ?)

                    ON CONFLICT(food_id) DO UPDATE SET
                        status = excluded.status,
                        source_id = excluded.source_id,
                        reviewed_at = excluded.reviewed_at,
                        notes = excluded.notes
                    """,
                    [
                        (
                            food["food_id"],
                            source_id,
                            "2026-11-10",
                            (
                                "Synthetic test fixture only. "
                                "Not a real halal certification."
                            ),
                        )
                        for food in foods
                    ],
                )

        finally:
            connection.close()

    def tearDown(self):
        self.session_manager.logout()

        # Discard the entire isolated database, including test profiles
        # and synthetic safety records.
        self.temp_directory.cleanup()

    # --------------------------------------------------
    # Test fixture helpers
    # --------------------------------------------------

    def create_test_profile(self, goal, weight_kg=70):
        profile_data = self.profile_service._validate_profile_data({
            "name": "Recommendation Test User",
            "age": 25,
            "sex": "male",
            "height_cm": 175,
            "weight_kg": weight_kg,
            "activity_level": "moderate",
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
        """Authenticate a test user using their database profile."""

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
    # Goal-based recommendations
    # --------------------------------------------------

    def test_all_goal_recommendations(self):
        goals = [
            "maintenance",
            "weight_gain",
            "weight_loss",
            "sports_nutrition",
        ]

        results = {}

        for goal in goals:
            user_id = self.create_test_profile(goal)
            self.login_as(user_id)

            result = self.service.get_recommendations(
                user_id=user_id,
                serving_grams=100,
                limit=5,
            )

            self.assertEqual(result["status"], "success")
            self.assertGreater(result["recommendation_count"], 0)
            self.assertEqual(len(result["recommendations"]), 5)

            results[goal] = result

        maintenance_top = (
            results["maintenance"]["recommendations"][0]["name"]
        )

        weight_loss_top = (
            results["weight_loss"]["recommendations"][0]["name"]
        )

        self.assertNotEqual(maintenance_top, weight_loss_top)

    def test_underweight_weight_loss_restriction(self):
        user_id = self.create_test_profile(
            goal="weight_loss",
            weight_kg=45,
        )

        self.login_as(user_id)

        result = self.service.get_recommendations(user_id)

        self.assertEqual(result["status"], "goal_restricted")
        self.assertEqual(result["recommendation_count"], 0)
        self.assertEqual(result["recommendations"], [])

    # --------------------------------------------------
    # Serving size calculations
    # --------------------------------------------------

    def test_serving_size_scaling(self):
        user_id = self.create_test_profile("maintenance")
        self.login_as(user_id)

        result_100g = self.service.get_recommendations(
            user_id=user_id,
            serving_grams=100,
            limit=29,
        )

        result_150g = self.service.get_recommendations(
            user_id=user_id,
            serving_grams=150,
            limit=29,
        )

        foods_100g = {
            food["food_id"]: food
            for food in result_100g["recommendations"]
        }

        foods_150g = {
            food["food_id"]: food
            for food in result_150g["recommendations"]
        }

        self.assertEqual(set(foods_100g), set(foods_150g))

        for food_id in foods_100g:
            energy_100g = (
                foods_100g[food_id]["nutrients"]["Energy"]["amount"]
            )

            energy_150g = (
                foods_150g[food_id]["nutrients"]["Energy"]["amount"]
            )

            self.assertAlmostEqual(
                energy_150g,
                energy_100g * 1.5,
                places=2,
            )

    # --------------------------------------------------
    # Nutrient handling
    # --------------------------------------------------

    def test_missing_nutrient_handling(self):
        food = {
            "nutrients": {
                "Energy": {
                    "amount": 100,
                    "unit": "kcal",
                    "source_id": 1,
                    "known": True,
                },
                "Protein": {
                    "amount": None,
                    "unit": "g",
                    "source_id": None,
                    "known": False,
                },
            }
        }

        protein_density = self.service._get_nutrient_density(
            food,
            "Protein",
        )

        self.assertIsNone(protein_density)

        zero_energy_food = {
            "nutrients": {
                "Energy": {
                    "amount": 0,
                    "unit": "kcal",
                    "source_id": 1,
                    "known": True,
                },
                "Protein": {
                    "amount": 10,
                    "unit": "g",
                    "source_id": 1,
                    "known": True,
                },
            }
        }

        density = self.service._get_nutrient_density(
            zero_energy_food,
            "Protein",
        )

        self.assertIsNone(density)

    # --------------------------------------------------
    # Input validation
    # --------------------------------------------------

    def test_invalid_serving_sizes(self):
        invalid_values = [
            0,
            -1,
            True,
            float("nan"),
            float("inf"),
            "100",
        ]

        for value in invalid_values:
            with self.subTest(serving_grams=value):
                with self.assertRaises(ValueError):
                    self.service.get_recommendations(
                        user_id=1,
                        serving_grams=value,
                    )

    def test_invalid_limits(self):
        invalid_values = [
            0,
            -1,
            1.5,
            True,
        ]

        for value in invalid_values:
            with self.subTest(limit=value):
                with self.assertRaises(ValueError):
                    self.service.get_recommendations(
                        user_id=1,
                        limit=value,
                    )

    # --------------------------------------------------
    # Authentication and account isolation
    # --------------------------------------------------

    def test_recommendations_require_authenticated_session(self):
        user_id = self.create_test_profile("maintenance")

        with self.assertRaises(RuntimeError):
            self.service.get_recommendations(user_id)

    def test_recommendations_reject_another_users_id(self):
        user_a = self.create_test_profile("maintenance")
        user_b = self.create_test_profile("weight_gain")

        self.login_as(user_a)

        with self.assertRaises(PermissionError):
            self.service.get_recommendations(user_b)

    def test_service_requires_session_or_authenticated_assessment(self):
        with self.assertRaises(ValueError):
            FoodRecommendationService(
                database_manager=self.database,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
