
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)
from src.nutrition_expert.services.allergy_service import AllergyService
from src.nutrition_expert.services.dietary_preference_service import (
    DietaryPreferenceService,
)
from src.nutrition_expert.services.nutrition_assessment_service import (
    NutritionAssessmentService,
)


class TestNutritionAssessmentService(unittest.TestCase):

    def setUp(self):
        # Use an isolated copy of the application database.
        # Test fixtures must never modify the user's real database.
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

        if not self.test_database_path.exists():
            self.database.initialize_database()

        self._install_test_safety_assessments()

        self.session_manager = SessionManager()

        self.profile_service = UserProfileService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.allergy_service = AllergyService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.preference_service = DietaryPreferenceService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.assessment_service = NutritionAssessmentService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.created_user_ids = []

    def _install_test_safety_assessments(self):
        """
        Add synthetic safety records to the isolated test database.

        These records exist only to test filtering behavior. They are not
        real-world halal certifications or laboratory allergen assessments.
        The temporary database is discarded after the test class finishes.
        """

        connection = self.database.get_connection()

        try:
            with connection:
                foods = connection.execute(
                    """
                    SELECT food_id
                    FROM foods
                    WHERE is_active = 1
                      AND dietary_type = 'vegetarian'
                    """
                ).fetchall()

                if not foods:
                    return

                peanut = connection.execute(
                    """
                    SELECT allergy_id
                    FROM allergies
                    WHERE allergen_name = 'Peanuts' COLLATE NOCASE
                    """
                ).fetchone()

                if peanut is None:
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
                        "Synthetic Food Safety Records",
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
                            "Synthetic Food Safety Records",
                            "https://example.invalid/test-fixtures",
                            "2026-11-10",
                        ),
                    )
                    source_id = cursor.lastrowid
                else:
                    source_id = source["source_id"]

                food_ids = [row["food_id"] for row in foods]
                reviewed_at = "2026-11-10"

                # Synthetic halal records for vegetarian test foods.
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
                            food_id,
                            source_id,
                            reviewed_at,
                            "Synthetic test fixture only; not a real certification.",
                        )
                        for food_id in food_ids
                    ],
                )

                peanut_id = peanut["allergy_id"]

                legacy_contains_ids = {
                    row["food_id"]
                    for row in connection.execute(
                        """
                        SELECT food_id
                        FROM food_allergens
                        WHERE allergy_id = ?
                        """,
                        (peanut_id,),
                    ).fetchall()
                }

                # Explicitly mark legacy peanut-linked foods as containing
                # peanuts in this isolated test database.
                connection.executemany(
                    """
                    INSERT INTO food_allergen_assessments (
                        food_id,
                        allergy_id,
                        status,
                        source_id,
                        reviewed_at,
                        notes
                    )
                    VALUES (?, ?, 'contains', ?, ?, ?)
                    ON CONFLICT(food_id, allergy_id) DO UPDATE SET
                        status = excluded.status,
                        source_id = excluded.source_id,
                        reviewed_at = excluded.reviewed_at,
                        notes = excluded.notes
                    """,
                    [
                        (
                            food_id,
                            peanut_id,
                            source_id,
                            reviewed_at,
                            "Synthetic test fixture only.",
                        )
                        for food_id in legacy_contains_ids
                    ],
                )

                # Only the remaining vegetarian foods receive synthetic
                # free-from records, allowing the tests to exercise the
                # combined dietary and allergen filtering path.
                verified_free_ids = [
                    food_id
                    for food_id in food_ids
                    if food_id not in legacy_contains_ids
                ]

                connection.executemany(
                    """
                    INSERT INTO food_allergen_assessments (
                        food_id,
                        allergy_id,
                        status,
                        source_id,
                        reviewed_at,
                        notes
                    )
                    VALUES (?, ?, 'free_from', ?, ?, ?)
                    ON CONFLICT(food_id, allergy_id) DO UPDATE SET
                        status = excluded.status,
                        source_id = excluded.source_id,
                        reviewed_at = excluded.reviewed_at,
                        notes = excluded.notes
                    """,
                    [
                        (
                            food_id,
                            peanut_id,
                            source_id,
                            reviewed_at,
                            "Synthetic test fixture only; not a real allergen analysis.",
                        )
                        for food_id in verified_free_ids
                    ],
                )

        finally:
            connection.close()

    def tearDown(self):
        self.session_manager.logout()

        # The isolated database and all synthetic fixture records are
        # discarded. The original application database remains untouched.
        self.temp_directory.cleanup()

    # --------------------------------------------------
    # Test helpers
    # --------------------------------------------------

    def create_test_profile(
        self,
        name="Assessment Test User",
        age=25,
        sex="male",
        height_cm=175,
        weight_kg=70,
        activity_level="moderate",
        goal="maintenance",
    ):
        """Create a temporary database profile for testing."""

        profile = self.profile_service._validate_profile_data({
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

    def login_as(self, user_id):
        """Authenticate a test user, switching sessions when necessary."""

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

            profile = dict(row) if row else None

        finally:
            connection.close()

        if profile is None:
            raise ValueError(
                f"Test profile with ID {user_id} does not exist."
            )

        self.session_manager.login(profile)

    # --------------------------------------------------
    # Complete assessment
    # --------------------------------------------------

    def test_complete_assessment(self):
        user_id = self.create_test_profile()

        self.login_as(user_id)

        result = self.assessment_service.generate_assessment(user_id)

        self.assertEqual(result["user_id"], user_id)
        self.assertIsNotNone(result["profile"])
        self.assertIsNotNone(result["calculations"])
        self.assertIsNotNone(result["allergies"])
        self.assertIsNotNone(result["dietary_preferences"])
        self.assertIsNotNone(result["food_filter"])
        self.assertIsNotNone(result["inference"])
        self.assertIsNotNone(result["safety_messages"])

    # --------------------------------------------------
    # Allergy filtering
    # --------------------------------------------------

    def test_allergy_filtering(self):
        user_id = self.create_test_profile()

        self.login_as(user_id)

        self.allergy_service.register_user_allergy(
            user_id,
            "Peanuts",
            "severe",
        )

        result = self.assessment_service.generate_assessment(user_id)

        self.assertTrue(result["allergies"])

        excluded_foods = result["food_filter"]["excluded_foods"]

        self.assertTrue(
            any(
                "peanut" in food["matched_allergens"].casefold()
                for food in excluded_foods
            )
        )

    # --------------------------------------------------
    # Dietary preference filtering
    # --------------------------------------------------

    def test_vegetarian_preference_filtering(self):
        user_id = self.create_test_profile()

        self.login_as(user_id)

        self.preference_service.register_preference(
            user_id,
            "diet_type",
            "vegetarian",
        )

        result = self.assessment_service.generate_assessment(user_id)

        food_filter = result["food_filter"]

        self.assertEqual(
            food_filter["selected_dietary_type"],
            "vegetarian",
        )

        self.assertTrue(result["dietary_preferences"])

        for food in food_filter["dietary_eligible_foods"]:
            self.assertEqual(food["dietary_type"], "vegetarian")

        for food in food_filter["combined_candidate_foods"]:
            self.assertEqual(food["dietary_type"], "vegetarian")

    def test_combined_dietary_and_allergy_filtering(self):
        user_id = self.create_test_profile()

        self.login_as(user_id)

        self.preference_service.register_preference(
            user_id,
            "diet_type",
            "vegetarian",
        )

        self.allergy_service.register_user_allergy(
            user_id,
            "Peanuts",
            "severe",
        )

        result = self.assessment_service.generate_assessment(user_id)

        food_filter = result["food_filter"]

        combined_candidates = food_filter["combined_candidate_foods"]
        excluded_foods = food_filter["excluded_foods"]

        self.assertTrue(combined_candidates)

        excluded_food_ids = {
            food["food_id"]
            for food in excluded_foods
        }

        for food in combined_candidates:
            self.assertEqual(food["dietary_type"], "vegetarian")
            self.assertNotIn(food["food_id"], excluded_food_ids)

    def test_conflicting_dietary_preferences(self):
        user_id = self.create_test_profile()

        self.login_as(user_id)

        legacy_preferences = [
            {
                "preference_type": "diet_type",
                "preference_value": "vegetarian",
            },
            {
                "preference_type": "diet_type",
                "preference_value": "non_vegetarian",
            },
        ]

        with patch.object(
            self.assessment_service.dietary_preference_service,
            "get_user_preferences",
            return_value=legacy_preferences,
        ):
            with self.assertRaisesRegex(
                ValueError,
                "conflicting dietary preferences",
            ):
                self.assessment_service.generate_assessment(user_id)

    # --------------------------------------------------
    # Inference engine
    # --------------------------------------------------

    def test_inference_results_are_included(self):
        user_id = self.create_test_profile()

        self.login_as(user_id)

        result = self.assessment_service.generate_assessment(user_id)

        self.assertIn("fired_rules", result["inference"])
        self.assertIn("recommendations", result["inference"])
        self.assertIn("alerts", result["inference"])
        self.assertIn("flags", result["inference"])

    # --------------------------------------------------
    # Safety handling
    # --------------------------------------------------

    def test_underweight_safety_message(self):
        user_id = self.create_test_profile(
            weight_kg=50,
            height_cm=180,
            goal="weight_loss",
        )

        self.login_as(user_id)

        result = self.assessment_service.generate_assessment(user_id)

        self.assertTrue(
            any(
                message["source"] == "inference_engine"
                and "BMI is below 18.5" in message["message"]
                for message in result["safety_messages"]
            )
        )

        self.assertTrue(result["inference"]["alerts"])

    # --------------------------------------------------
    # Validation and authentication
    # --------------------------------------------------

    def test_missing_user_profile(self):
        user_id = self.create_test_profile()

        self.login_as(user_id)

        with patch.object(
            self.assessment_service.profile_service,
            "get_profile",
            return_value=None,
        ):
            with self.assertRaisesRegex(
                ValueError,
                "does not exist",
            ):
                self.assessment_service.generate_assessment(user_id)

    def test_assessment_requires_authenticated_session(self):
        user_id = self.create_test_profile()

        with self.assertRaises(RuntimeError):
            self.assessment_service.generate_assessment(user_id)

    def test_assessment_rejects_another_users_id(self):
        user_a = self.create_test_profile(name="User A")
        user_b = self.create_test_profile(name="User B")

        self.login_as(user_a)

        with self.assertRaises(PermissionError):
            self.assessment_service.generate_assessment(user_b)

    # --------------------------------------------------
    # Account isolation
    # --------------------------------------------------

    def test_assessments_are_isolated_between_users(self):
        user_a = self.create_test_profile(name="User A")
        user_b = self.create_test_profile(name="User B")

        self.login_as(user_a)

        self.preference_service.register_preference(
            user_a,
            "diet_type",
            "vegetarian",
        )

        self.allergy_service.register_user_allergy(
            user_a,
            "Peanuts",
            "severe",
        )

        result_a = self.assessment_service.generate_assessment(user_a)

        self.login_as(user_b)

        self.preference_service.register_preference(
            user_b,
            "diet_type",
            "non_vegetarian",
        )

        result_b = self.assessment_service.generate_assessment(user_b)

        self.assertEqual(result_a["user_id"], user_a)
        self.assertEqual(result_b["user_id"], user_b)

        self.assertEqual(
            result_a["dietary_preferences"][0]["preference_value"],
            "vegetarian",
        )

        self.assertEqual(
            result_b["dietary_preferences"][0]["preference_value"],
            "non_vegetarian",
        )

        self.assertEqual(len(result_a["allergies"]), 1)
        self.assertEqual(result_b["allergies"], [])

        self.assertEqual(
            result_a["allergies"][0]["allergen_name"],
            "Peanuts",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
