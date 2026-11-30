
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.dietary_filter import DietaryFilter


class TestDietaryFilter(unittest.TestCase):

    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()

        project_root = Path(__file__).resolve().parents[1]
        source_database_path = project_root / "nutrition.db"

        if not source_database_path.exists():
            raise FileNotFoundError(
                f"Project database was not found: {source_database_path}"
            )

        temporary_database_path = (
            Path(self.temp_directory.name) / "dietary_filter_test.db"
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

        self.database = DatabaseManager(temporary_database_path)
        self.dietary_filter = DietaryFilter(self.database)

    def tearDown(self):
        self.temp_directory.cleanup()

    # --------------------------------------------------
    # Database helpers
    # --------------------------------------------------

    def get_active_food_ids(self):
        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                """
                SELECT food_id
                FROM foods
                WHERE is_active = 1
                ORDER BY food_id
                """
            ).fetchall()

            return {row["food_id"] for row in rows}

        finally:
            connection.close()

    def get_food_id(self, name):
        connection = self.database.get_connection()

        try:
            row = connection.execute(
                """
                SELECT food_id
                FROM foods
                WHERE name = ?
                """,
                (name,),
            ).fetchone()

            self.assertIsNotNone(row)
            return row["food_id"]

        finally:
            connection.close()

    def get_allergy_id(self, allergen_name):
        connection = self.database.get_connection()

        try:
            row = connection.execute(
                """
                SELECT allergy_id
                FROM allergies
                WHERE allergen_name = ?
                """,
                (allergen_name,),
            ).fetchone()

            self.assertIsNotNone(row)
            return row["allergy_id"]

        finally:
            connection.close()

    def add_verified_free_from_assessments(self, allergen_name):
        allergy_id = self.get_allergy_id(allergen_name)
        food_ids = self.get_active_food_ids()

        connection = self.database.get_connection()

        try:
            source_row = connection.execute(
                """
                SELECT source_id
                FROM sources
                ORDER BY source_id
                LIMIT 1
                """
            ).fetchone()

            self.assertIsNotNone(
                source_row,
                "The test database must contain at least one evidence source."
            )

            source_id = source_row["source_id"]

            for food_id in food_ids:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO food_allergen_assessments (
                        food_id,
                        allergy_id,
                        status,
                        source_id,
                        reviewed_at,
                        notes
                    )
                    VALUES (?, ?, 'free_from', ?, ?, ?)
                    """,
                    (
                        food_id,
                        allergy_id,
                        source_id,
                        "2026-11-12",
                        "Controlled test evidence.",
                    ),
                )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    # --------------------------------------------------
    # Allergy catalog
    # --------------------------------------------------

    def test_get_allergy_catalog_returns_database_allergens(self):
        catalog = self.dietary_filter.get_allergy_catalog()

        self.assertEqual(len(catalog), 9)

        names = {
            item["allergen_name"]
            for item in catalog
        }

        self.assertIn("Peanuts", names)
        self.assertIn("Milk", names)
        self.assertIn("Eggs", names)

        for item in catalog:
            self.assertIn("allergy_id", item)
            self.assertIn("allergen_name", item)
            self.assertIn("category", item)

    # --------------------------------------------------
    # Input validation
    # --------------------------------------------------

    def test_non_list_allergen_input_rejected(self):
        invalid_inputs = [
            "Peanuts",
            123,
            None,
            {"Peanuts": True},
        ]

        for invalid_input in invalid_inputs:
            with self.subTest(value=invalid_input):
                with self.assertRaises(ValueError):
                    self.dietary_filter.filter_foods_by_allergies(
                        invalid_input
                    )

    def test_non_string_allergen_names_rejected(self):
        invalid_inputs = [
            ["Peanuts", 123],
            [None],
            [True],
        ]

        for invalid_input in invalid_inputs:
            with self.subTest(value=invalid_input):
                with self.assertRaises(ValueError):
                    self.dietary_filter.filter_foods_by_allergies(
                        invalid_input
                    )

    def test_unknown_allergen_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown allergens"):
            self.dietary_filter.filter_foods_by_allergies(
                ["Unknown Allergen"]
            )

    def test_invalid_dietary_type_rejected(self):
        with self.assertRaisesRegex(ValueError, "Invalid dietary type"):
            self.dietary_filter.filter_foods_by_allergies(
                [],
                dietary_type="vegan",
            )

    def test_non_string_dietary_type_rejected(self):
        with self.assertRaises(ValueError):
            self.dietary_filter.filter_foods_by_allergies(
                [],
                dietary_type=123,
            )

    # --------------------------------------------------
    # Allergen normalization
    # --------------------------------------------------

    def test_allergen_names_are_normalized(self):
        result = self.dietary_filter.filter_foods_by_allergies(
            ["  PEANUTS  "]
        )

        self.assertEqual(
            result["selected_allergens"],
            ["peanuts"],
        )

    def test_empty_allergen_names_are_ignored(self):
        result = self.dietary_filter.filter_foods_by_allergies(
            ["", "   "]
        )

        self.assertEqual(result["selected_allergens"], [])
        self.assertEqual(result["unmatched_foods"], [])
        self.assertIsNone(result["unmatched_foods_warning"])

    # --------------------------------------------------
    # Halal eligibility
    # --------------------------------------------------

    def test_only_verified_halal_foods_are_eligible(self):
        result = self.dietary_filter.filter_foods_by_allergies([])

        active_food_ids = self.get_active_food_ids()

        eligible_ids = {
            food["food_id"]
            for food in result["halal_eligible_foods"]
        }

        unverified_ids = {
            food["food_id"]
            for food in result["halal_unverified_foods"]
        }
        excluded_ids = {
            food["food_id"]
            for food in result["halal_excluded_foods"]
        }

        # The expanded catalogue includes foods whose species may be
        # permissible but whose source/slaughter status is not established.
        # Keep those foods out of halal-eligible results until they have a
        # sourced assessment, while accounting for every active catalogue row.
        self.assertTrue(eligible_ids.issubset(active_food_ids))
        self.assertTrue(unverified_ids.issubset(active_food_ids))
        self.assertTrue(excluded_ids.issubset(active_food_ids))
        self.assertEqual(
            eligible_ids | unverified_ids | excluded_ids,
            active_food_ids,
        )
        self.assertTrue(eligible_ids.isdisjoint(unverified_ids))
        self.assertTrue(eligible_ids.isdisjoint(excluded_ids))
        self.assertEqual(
            result["halal_unverified_count"],
            len(unverified_ids),
        )
        self.assertEqual(result["halal_excluded_foods"], [])

    def test_food_without_halal_assessment_is_excluded(self):
        food_id = next(iter(self.get_active_food_ids()))

        connection = self.database.get_connection()

        try:
            connection.execute(
                """
                DELETE FROM food_halal_assessments
                WHERE food_id = ?
                """,
                (food_id,),
            )
            connection.commit()

        finally:
            connection.close()

        result = self.dietary_filter.filter_foods_by_allergies([])

        eligible_ids = {
            food["food_id"]
            for food in result["halal_eligible_foods"]
        }

        unverified_ids = {
            food["food_id"]
            for food in result["halal_unverified_foods"]
        }

        combined_ids = {
            food["food_id"]
            for food in result["combined_candidate_foods"]
        }

        self.assertNotIn(food_id, eligible_ids)
        self.assertIn(food_id, unverified_ids)
        self.assertNotIn(food_id, combined_ids)
        self.assertGreater(len(result["halal_warnings"]), 0)

    # --------------------------------------------------
    # Dietary type filtering
    # --------------------------------------------------

    def test_vegetarian_filter_excludes_non_vegetarian_foods(self):
        result = self.dietary_filter.filter_foods_by_allergies(
            [],
            dietary_type="vegetarian",
        )

        for food in result["dietary_eligible_foods"]:
            self.assertEqual(food["dietary_type"], "vegetarian")

        for food in result["dietary_excluded_foods"]:
            self.assertNotEqual(food["dietary_type"], "vegetarian")

    def test_non_vegetarian_filter_includes_vegetarian_foods(self):
        result = self.dietary_filter.filter_foods_by_allergies(
            [],
            dietary_type="non_vegetarian",
        )

        for food in result["dietary_eligible_foods"]:
            self.assertIn(
                food["dietary_type"],
                {"vegetarian", "non_vegetarian"},
            )

    def test_dietary_type_is_case_insensitive(self):
        result = self.dietary_filter.filter_foods_by_allergies(
            [],
            dietary_type="  VEGETARIAN  ",
        )

        self.assertEqual(
            result["selected_dietary_type"],
            "vegetarian",
        )

    # --------------------------------------------------
    # Allergen evidence and safe eligibility
    # --------------------------------------------------

    def test_missing_free_from_evidence_is_treated_as_unknown(self):
        result = self.dietary_filter.filter_foods_by_allergies(
            ["Peanuts"]
        )

        active_food_count = len(self.get_active_food_ids())

        self.assertEqual(
            result["combined_candidate_count"],
            0,
        )

        self.assertEqual(
            result["unmatched_food_count"],
            active_food_count - result["excluded_food_count"],
        )

        self.assertGreater(
            result["unmatched_food_count"],
            0,
        )

        self.assertIsNotNone(
            result["unmatched_foods_warning"]
        )

        coverage = result["allergen_coverage"][0]

        self.assertEqual(
            coverage["allergen_name"],
            "Peanuts",
        )

        self.assertEqual(
            coverage["mapping_status"],
            "incomplete",
        )

    def test_verified_free_from_evidence_allows_eligible_foods(self):
        self.add_verified_free_from_assessments("Peanuts")

        result = self.dietary_filter.filter_foods_by_allergies(
            ["Peanuts"]
        )

        active_food_ids = self.get_active_food_ids()

        eligible_ids = {
            food["food_id"]
            for food in result["combined_candidate_foods"]
        }

        self.assertGreater(len(eligible_ids), 0)

        self.assertTrue(
            eligible_ids.issubset(active_food_ids)
        )

        self.assertEqual(
            result["unmatched_food_count"],
            0,
        )

        self.assertIsNone(
            result["unmatched_foods_warning"]
        )

        coverage = result["allergen_coverage"][0]

        self.assertEqual(
            coverage["mapping_status"],
            "complete",
        )

    def test_legacy_contains_record_overrides_free_from_assessment(self):
        self.add_verified_free_from_assessments("Peanuts")

        connection = self.database.get_connection()

        try:
            row = connection.execute(
                """
                SELECT food_id
                FROM food_allergens
                WHERE allergy_id = ?
                LIMIT 1
                """,
                (self.get_allergy_id("Peanuts"),),
            ).fetchone()

            self.assertIsNotNone(row)
            peanut_food_id = row["food_id"]

        finally:
            connection.close()

        result = self.dietary_filter.filter_foods_by_allergies(
            ["Peanuts"]
        )

        excluded = {
            food["food_id"]: food
            for food in result["excluded_foods"]
        }

        candidates = {
            food["food_id"]
            for food in result["combined_candidate_foods"]
        }

        self.assertIn(peanut_food_id, excluded)
        self.assertNotIn(peanut_food_id, candidates)

        self.assertIn(
            "Peanuts",
            excluded[peanut_food_id]["matched_allergens"],
        )

    def test_contains_assessment_excludes_food(self):
        self.add_verified_free_from_assessments("Peanuts")

        food_id = next(iter(self.get_active_food_ids()))
        allergy_id = self.get_allergy_id("Peanuts")

        connection = self.database.get_connection()

        try:
            source_id = connection.execute(
                """
                SELECT source_id
                FROM sources
                ORDER BY source_id
                LIMIT 1
                """
            ).fetchone()["source_id"]

            connection.execute(
                """
                INSERT OR REPLACE INTO food_allergen_assessments (
                    food_id,
                    allergy_id,
                    status,
                    source_id,
                    reviewed_at,
                    notes
                )
                VALUES (?, ?, 'contains', ?, ?, ?)
                """,
                (
                    food_id,
                    allergy_id,
                    source_id,
                    "2026-11-12",
                    "Controlled positive test evidence.",
                ),
            )

            connection.commit()

        finally:
            connection.close()

        result = self.dietary_filter.filter_foods_by_allergies(
            ["Peanuts"]
        )

        excluded_ids = {
            food["food_id"]
            for food in result["excluded_foods"]
        }

        candidate_ids = {
            food["food_id"]
            for food in result["combined_candidate_foods"]
        }

        self.assertIn(food_id, excluded_ids)
        self.assertNotIn(food_id, candidate_ids)

    # --------------------------------------------------
    # Combined filtering
    # --------------------------------------------------

    def test_combined_candidates_respect_dietary_type_and_halal(self):
        result = self.dietary_filter.filter_foods_by_allergies(
            [],
            dietary_type="vegetarian",
        )

        halal_ids = {
            item["food_id"]
            for item in result["halal_eligible_foods"]
        }

        for food in result["combined_candidate_foods"]:
            self.assertEqual(food["dietary_type"], "vegetarian")
            self.assertIn(food["food_id"], halal_ids)

    def test_result_counts_match_returned_food_lists(self):
        result = self.dietary_filter.filter_foods_by_allergies([])

        self.assertEqual(
            result["total_active_foods"],
            len(self.get_active_food_ids()),
        )

        self.assertEqual(
            result["halal_eligible_count"],
            len(result["halal_eligible_foods"]),
        )

        self.assertEqual(
            result["halal_unverified_count"],
            len(result["halal_unverified_foods"]),
        )

        self.assertEqual(
            result["dietary_eligible_count"],
            len(result["dietary_eligible_foods"]),
        )

        self.assertEqual(
            result["dietary_excluded_count"],
            len(result["dietary_excluded_foods"]),
        )

        self.assertEqual(
            result["combined_candidate_count"],
            len(result["combined_candidate_foods"]),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
