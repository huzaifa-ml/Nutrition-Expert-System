
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.food_catalog_service import (
    FoodCatalogService,
)


class TestFoodCatalogService(unittest.TestCase):

    def setUp(self):
        # Clone the application database into an isolated test database.
        self.temp_directory = tempfile.TemporaryDirectory()

        self.test_database_path = (
            Path(self.temp_directory.name) / "nutrition_catalog_test.db"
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
        self.database.initialize_database()

        self.service = FoodCatalogService(
            database_manager=self.database,
        )

        self.fixture_source_id = self._create_test_source()
        self.fixture_foods = self._create_test_foods()
        self.fixture_allergy_id = self._get_or_create_test_allergy()

        self._install_test_assessments()
        self._install_test_nutrient()

    def tearDown(self):
        # Discard the isolated database and all synthetic test records.
        self.temp_directory.cleanup()

    # --------------------------------------------------
    # Fixture helpers
    # --------------------------------------------------

    def _create_test_source(self):
        connection = self.database.get_connection()

        try:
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
                    "Synthetic Food Catalogue Test Evidence",
                    "https://example.invalid/catalog-test",
                    "2026-11-12",
                ),
            )

            connection.commit()
            return cursor.lastrowid

        finally:
            connection.close()

    def _create_test_foods(self):
        foods = [
            (
                "Catalog Fixture Apple",
                "Catalog Test Category",
                "Raw",
                1,
                "vegetarian",
            ),
            (
                "Catalog Fixture Almond",
                "Catalog Test Category",
                "Raw",
                1,
                "vegetarian",
            ),
            (
                "Catalog Fixture Oats",
                "Catalog Test Grains",
                "Cooked",
                1,
                "vegetarian",
            ),
            (
                "Catalog Fixture Archived",
                "Catalog Test Category",
                "Raw",
                0,
                "unknown",
            ),
            (
                "Catalog Fixture 100% Natural",
                "Catalog Test Special",
                "Raw",
                1,
                "unknown",
            ),
        ]

        connection = self.database.get_connection()

        try:
            created = {}

            with connection:
                for name, category, preparation, active, dietary_type in foods:
                    cursor = connection.execute(
                        """
                        INSERT INTO foods (
                            name,
                            category,
                            preparation,
                            is_active,
                            dietary_type
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            name,
                            category,
                            preparation,
                            active,
                            dietary_type,
                        ),
                    )

                    created[name] = cursor.lastrowid

            return created

        finally:
            connection.close()

    def _get_or_create_test_allergy(self):
        connection = self.database.get_connection()

        try:
            row = connection.execute(
                """
                SELECT allergy_id
                FROM allergies
                WHERE allergen_name = ?
                """,
                ("Catalog Test Allergen",),
            ).fetchone()

            if row is not None:
                return row["allergy_id"]

            cursor = connection.execute(
                """
                INSERT INTO allergies (
                    allergen_name,
                    category
                )
                VALUES (?, ?)
                """,
                (
                    "Catalog Test Allergen",
                    "test",
                ),
            )

            connection.commit()
            return cursor.lastrowid

        finally:
            connection.close()

    def _install_test_assessments(self):
        connection = self.database.get_connection()

        apple_id = self.fixture_foods["Catalog Fixture Apple"]
        almond_id = self.fixture_foods["Catalog Fixture Almond"]
        oats_id = self.fixture_foods["Catalog Fixture Oats"]

        try:
            with connection:

                # Synthetic verification record for testing only.
                connection.execute(
                    """
                    INSERT INTO food_halal_assessments (
                        food_id,
                        status,
                        source_id,
                        reviewed_at,
                        notes
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        apple_id,
                        "verified_halal",
                        self.fixture_source_id,
                        "2026-11-12",
                        "Synthetic test evidence only.",
                    ),
                )

                # Explicit negative status.
                connection.execute(
                    """
                    INSERT INTO food_halal_assessments (
                        food_id,
                        status,
                        source_id,
                        reviewed_at,
                        notes
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        almond_id,
                        "not_halal",
                        self.fixture_source_id,
                        "2026-11-12",
                        "Synthetic test record only.",
                    ),
                )

                # Oats deliberately receive no halal assessment.
                # Their status must therefore remain unknown.

                # Apple has evidence-backed free_from assessment.
                connection.execute(
                    """
                    INSERT INTO food_allergen_assessments (
                        food_id,
                        allergy_id,
                        status,
                        source_id,
                        reviewed_at,
                        notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        apple_id,
                        self.fixture_allergy_id,
                        "free_from",
                        self.fixture_source_id,
                        "2026-11-12",
                        "Synthetic test evidence only.",
                    ),
                )

                # Almond has positive contains assessment.
                connection.execute(
                    """
                    INSERT INTO food_allergen_assessments (
                        food_id,
                        allergy_id,
                        status,
                        source_id,
                        reviewed_at,
                        notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        almond_id,
                        self.fixture_allergy_id,
                        "contains",
                        self.fixture_source_id,
                        "2026-11-12",
                        "Synthetic test evidence only.",
                    ),
                )

                # Also add legacy positive evidence for almond.
                # Positive evidence must take precedence.
                connection.execute(
                    """
                    INSERT OR IGNORE INTO food_allergens (
                        food_id,
                        allergy_id
                    )
                    VALUES (?, ?)
                    """,
                    (
                        almond_id,
                        self.fixture_allergy_id,
                    ),
                )

                # Oats deliberately have no allergen assessment.

        finally:
            connection.close()

    def _install_test_nutrient(self):
        connection = self.database.get_connection()

        food_id = self.fixture_foods["Catalog Fixture Apple"]

        try:
            nutrient = connection.execute(
                """
                SELECT nutrient_id, unit
                FROM nutrients
                WHERE name = ?
                """,
                ("Energy",),
            ).fetchone()

            if nutrient is None:
                self.skipTest(
                    "The application database has no Energy nutrient record."
                )

            connection.execute(
                """
                INSERT INTO food_nutrients (
                    food_id,
                    nutrient_id,
                    amount,
                    basis_grams,
                    source_id
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    food_id,
                    nutrient["nutrient_id"],
                    52,
                    100,
                    self.fixture_source_id,
                ),
            )

            connection.commit()

        finally:
            connection.close()

    # --------------------------------------------------
    # Food listing
    # --------------------------------------------------

    def test_get_foods_returns_only_active_foods(self):
        result = self.service.get_foods(
            search="Catalog Fixture",
        )

        names = [
            food["name"]
            for food in result["foods"]
        ]

        self.assertIn("Catalog Fixture Apple", names)
        self.assertIn("Catalog Fixture Almond", names)
        self.assertIn("Catalog Fixture Oats", names)

        self.assertNotIn("Catalog Fixture Archived", names)

    def test_search_is_case_insensitive(self):
        result = self.service.get_foods(
            search="cAtAlOg FiXtUrE aPpLe",
        )

        self.assertEqual(len(result["foods"]), 1)
        self.assertEqual(
            result["foods"][0]["name"],
            "Catalog Fixture Apple",
        )

    def test_search_escapes_sql_like_wildcards(self):
        result = self.service.get_foods(
            search="100%",
        )

        self.assertEqual(len(result["foods"]), 1)
        self.assertEqual(
            result["foods"][0]["name"],
            "Catalog Fixture 100% Natural",
        )

    def test_category_filter(self):
        result = self.service.get_foods(
            search="Catalog Fixture",
            category="Catalog Test Category",
        )

        names = {
            food["name"]
            for food in result["foods"]
        }

        self.assertEqual(
            names,
            {
                "Catalog Fixture Apple",
                "Catalog Fixture Almond",
            },
        )

    def test_dietary_type_filter(self):
        result = self.service.get_foods(
            search="Catalog Fixture",
            dietary_type="VEGETARIAN",
        )

        self.assertGreater(len(result["foods"]), 0)

        for food in result["foods"]:
            self.assertEqual(food["dietary_type"], "vegetarian")

    # --------------------------------------------------
    # Pagination
    # --------------------------------------------------

    def test_pagination_returns_consistent_results(self):
        first_page = self.service.get_foods(
            search="Catalog Fixture",
            limit=2,
            offset=0,
        )

        second_page = self.service.get_foods(
            search="Catalog Fixture",
            limit=2,
            offset=2,
        )

        self.assertEqual(first_page["total_count"], 4)
        self.assertEqual(second_page["total_count"], 4)

        self.assertEqual(len(first_page["foods"]), 2)
        self.assertEqual(len(second_page["foods"]), 2)

        first_ids = {
            food["food_id"]
            for food in first_page["foods"]
        }

        second_ids = {
            food["food_id"]
            for food in second_page["foods"]
        }

        self.assertTrue(first_page["has_more"])
        self.assertFalse(second_page["has_more"])

        self.assertTrue(first_ids.isdisjoint(second_ids))

    # --------------------------------------------------
    # Food details and nutrient evidence
    # --------------------------------------------------

    def test_food_details_include_nutrients_and_source_metadata(self):
        food_id = self.fixture_foods["Catalog Fixture Apple"]

        result = self.service.get_food_details(food_id)

        self.assertIsNotNone(result)
        self.assertEqual(result["food_id"], food_id)

        energy = next(
            (
                nutrient
                for nutrient in result["nutrients"]
                if nutrient["name"] == "Energy"
            ),
            None,
        )

        self.assertIsNotNone(energy)
        self.assertEqual(energy["amount"], 52)
        self.assertEqual(energy["basis_grams"], 100)
        self.assertEqual(
            energy["source_id"],
            self.fixture_source_id,
        )
        self.assertEqual(
            energy["source_organization"],
            "Automated Test Fixtures",
        )
        self.assertEqual(
            energy["source_title"],
            "Synthetic Food Catalogue Test Evidence",
        )

    def test_inactive_food_details_return_none(self):
        food_id = self.fixture_foods["Catalog Fixture Archived"]

        self.assertIsNone(
            self.service.get_food_details(food_id)
        )

    def test_nonexistent_food_details_return_none(self):
        self.assertIsNone(
            self.service.get_food_details(999999999)
        )

    # --------------------------------------------------
    # Halal assessment safety
    # --------------------------------------------------

    def test_verified_halal_status_requires_evidence(self):
        apple_id = self.fixture_foods["Catalog Fixture Apple"]

        result = self.service.get_food_details(apple_id)

        self.assertEqual(
            result["halal_assessment"]["status"],
            "verified_halal",
        )

        self.assertEqual(
            result["halal_assessment"]["source_id"],
            self.fixture_source_id,
        )

    def test_not_halal_status_is_preserved(self):
        almond_id = self.fixture_foods["Catalog Fixture Almond"]

        result = self.service.get_food_details(almond_id)

        self.assertEqual(
            result["halal_assessment"]["status"],
            "not_halal",
        )

    def test_missing_halal_assessment_is_unknown(self):
        oats_id = self.fixture_foods["Catalog Fixture Oats"]

        result = self.service.get_food_details(oats_id)

        self.assertEqual(
            result["halal_assessment"]["status"],
            "unknown",
        )

    def test_food_listing_reports_unknown_halal_status(self):
        result = self.service.get_foods(
            search="Catalog Fixture Oats",
        )

        self.assertEqual(len(result["foods"]), 1)
        self.assertEqual(
            result["foods"][0]["halal_status"],
            "unknown",
        )

    # --------------------------------------------------
    # Allergen assessment safety
    # --------------------------------------------------

    def test_evidence_backed_free_from_status_is_preserved(self):
        apple_id = self.fixture_foods["Catalog Fixture Apple"]

        result = self.service.get_food_details(apple_id)

        assessment = next(
            item
            for item in result["allergen_assessments"]
            if item["allergy_id"] == self.fixture_allergy_id
        )

        self.assertEqual(assessment["status"], "free_from")
        self.assertEqual(
            assessment["assessment_source_id"],
            self.fixture_source_id,
        )

    def test_positive_allergen_evidence_takes_precedence(self):
        almond_id = self.fixture_foods["Catalog Fixture Almond"]

        result = self.service.get_food_details(almond_id)

        assessment = next(
            item
            for item in result["allergen_assessments"]
            if item["allergy_id"] == self.fixture_allergy_id
        )

        self.assertEqual(assessment["status"], "contains")
        self.assertEqual(assessment["legacy_contains"], 1)

    def test_missing_allergen_evidence_is_unknown(self):
        oats_id = self.fixture_foods["Catalog Fixture Oats"]

        result = self.service.get_food_details(oats_id)

        assessment = next(
            item
            for item in result["allergen_assessments"]
            if item["allergy_id"] == self.fixture_allergy_id
        )

        self.assertEqual(assessment["status"], "unknown")

    # --------------------------------------------------
    # Catalogue metadata
    # --------------------------------------------------

    def test_get_categories_returns_active_food_categories(self):
        categories = self.service.get_categories()

        self.assertIn("Catalog Test Category", categories)
        self.assertIn("Catalog Test Grains", categories)

    def test_get_dietary_types_returns_active_food_types(self):
        dietary_types = self.service.get_dietary_types()

        self.assertIn("vegetarian", dietary_types)
        self.assertIn("unknown", dietary_types)

    # --------------------------------------------------
    # Input validation
    # --------------------------------------------------

    def test_invalid_dietary_type_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.get_foods(
                dietary_type="invalid_type",
            )

    def test_invalid_search_and_category_values_are_rejected(self):
        with self.assertRaises(ValueError):
            self.service.get_foods(search=123)

        with self.assertRaises(ValueError):
            self.service.get_foods(category=123)

    def test_invalid_pagination_is_rejected(self):
        invalid_values = [
            (0, 0),
            (-1, 0),
            (201, 0),
            (1.5, 0),
            (True, 0),
            (10, -1),
            (10, 1.5),
            (10, True),
        ]

        for limit, offset in invalid_values:
            with self.subTest(limit=limit, offset=offset):
                with self.assertRaises(ValueError):
                    self.service.get_foods(
                        limit=limit,
                        offset=offset,
                    )

    def test_invalid_food_ids_are_rejected(self):
        invalid_ids = [
            0,
            -1,
            1.5,
            True,
            "1",
            None,
        ]

        for food_id in invalid_ids:
            with self.subTest(food_id=food_id):
                with self.assertRaises(ValueError):
                    self.service.get_food_details(food_id)


if __name__ == "__main__":
    unittest.main(verbosity=2)
