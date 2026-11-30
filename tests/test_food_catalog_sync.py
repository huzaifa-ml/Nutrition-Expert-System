import json
import tempfile
import unittest
from pathlib import Path

from scripts.seed_pakistani_non_vegetarian_foods import FOODS as PAKISTANI_FOODS
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.database.food_catalog_sync import (
    CATALOG_PATH,
    sync_complete_food_catalog,
)
from src.nutrition_expert.database.seed_foods import ADDITIONAL_FOODS
from src.nutrition_expert.services.food_catalog_service import (
    FoodCatalogService,
)


class TestCompleteFoodCatalogSync(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database = DatabaseManager(
            Path(self.temp_directory.name) / "catalog-sync-test.db"
        )
        self.database.initialize_database()

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_fresh_database_has_all_sourced_foods_active_and_searchable(self):
        result = sync_complete_food_catalog(self.database)

        self.assertEqual(result["food_count"], 82)
        self.assertEqual(result["active_food_count"], 82)
        self.assertEqual(result["inactive_food_count"], 0)
        self.assertEqual(result["added_foods"], 82)

        catalog = FoodCatalogService(self.database).get_foods(limit=100)
        self.assertEqual(catalog["total_count"], 82)
        self.assertEqual(len(catalog["foods"]), 82)

        connection = self.database.get_connection()
        try:
            chicken = connection.execute(
                "SELECT food_id FROM foods WHERE name = ? AND is_active = 1",
                ("Chicken breast, meat only, cooked, roasted",),
            ).fetchone()
            self.assertIsNotNone(chicken)

            fact = connection.execute(
                """
                SELECT fn.amount, n.name AS nutrient, s.title AS source
                FROM food_nutrients fn
                JOIN nutrients n ON n.nutrient_id = fn.nutrient_id
                LEFT JOIN sources s ON s.source_id = fn.source_id
                WHERE fn.food_id = ? AND n.name = 'Energy'
                """,
                (chicken["food_id"],),
            ).fetchone()
            self.assertIsNotNone(fact)
            self.assertIsNotNone(fact["source"])

            self.assertGreater(
                connection.execute(
                    "SELECT COUNT(*) FROM food_nutrients WHERE source_id IS NOT NULL"
                ).fetchone()[0],
                0,
            )
        finally:
            connection.close()

    def test_existing_53_food_database_is_completed_without_overwriting(self):
        existing_names = {
            food["name"] for food in ADDITIONAL_FOODS
        } | {food[0] for food in PAKISTANI_FOODS}
        self.assertEqual(len(existing_names), 53)

        connection = self.database.get_connection()
        try:
            connection.execute(
                "INSERT INTO nutrients (name, unit) VALUES ('Energy', 'kcal')"
            )
            energy_id = connection.execute(
                "SELECT nutrient_id FROM nutrients WHERE name = 'Energy'"
            ).fetchone()["nutrient_id"]

            for name in sorted(existing_names):
                is_customized = name == "Corn bread"
                connection.execute(
                    """
                    INSERT INTO foods
                        (name, category, preparation, is_active, dietary_type)
                    VALUES (?, ?, ?, 0, 'unknown')
                    """,
                    (
                        name,
                        "User category" if is_customized else "Legacy category",
                        "User preparation" if is_customized else "Legacy preparation",
                    ),
                )

            corn_bread_id = connection.execute(
                "SELECT food_id FROM foods WHERE name = 'Corn bread'"
            ).fetchone()["food_id"]
            connection.execute(
                """
                INSERT INTO food_nutrients
                    (food_id, nutrient_id, amount, basis_grams, source_id)
                VALUES (?, ?, 999, 100, NULL)
                """,
                (corn_bread_id, energy_id),
            )
            connection.commit()
        finally:
            connection.close()

        result = sync_complete_food_catalog(self.database)
        self.assertEqual(result["food_count"], 82)
        self.assertEqual(result["active_food_count"], 82)
        self.assertEqual(result["inactive_food_count"], 0)
        self.assertEqual(result["added_foods"], 29)

        connection = self.database.get_connection()
        try:
            preserved = connection.execute(
                """
                SELECT f.category, f.preparation, f.dietary_type, f.is_active,
                       fn.amount, fn.source_id
                FROM foods f
                JOIN food_nutrients fn ON fn.food_id = f.food_id
                JOIN nutrients n ON n.nutrient_id = fn.nutrient_id
                WHERE f.name = 'Corn bread' AND n.name = 'Energy'
                """
            ).fetchone()
            self.assertEqual(preserved["category"], "User category")
            self.assertEqual(preserved["preparation"], "User preparation")
            self.assertEqual(preserved["dietary_type"], "unknown")
            self.assertEqual(preserved["is_active"], 1)
            self.assertEqual(preserved["amount"], 999)
            self.assertIsNone(preserved["source_id"])
        finally:
            connection.close()

    def test_sync_is_idempotent_and_unknown_measurements_stay_absent(self):
        first = sync_complete_food_catalog(self.database)
        connection = self.database.get_connection()
        try:
            before = {
                table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in (
                    "foods",
                    "food_nutrients",
                    "food_allergens",
                    "food_allergen_assessments",
                    "food_halal_assessments",
                    "sources",
                    "assertions",
                )
            }
            almonds_id = connection.execute(
                "SELECT food_id FROM foods WHERE name = 'Almonds'"
            ).fetchone()["food_id"]
            vitamin_c = connection.execute(
                "SELECT nutrient_id FROM nutrients WHERE name = 'Vitamin C'"
            ).fetchone()
            if vitamin_c:
                unknown_fact = connection.execute(
                    """
                    SELECT 1 FROM food_nutrients
                    WHERE food_id = ? AND nutrient_id = ?
                    """,
                    (almonds_id, vitamin_c["nutrient_id"]),
                ).fetchone()
                self.assertIsNone(unknown_fact)
        finally:
            connection.close()

        second = sync_complete_food_catalog(self.database)
        self.assertEqual(second["added_foods"], 0)
        self.assertEqual(second["added_nutrients"], 0)

        connection = self.database.get_connection()
        try:
            after = {
                table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in before
            }
            self.assertEqual(after, before)
            self.assertEqual(first["food_count"], 82)
        finally:
            connection.close()

    def test_bundled_catalog_is_complete_and_has_no_duplicate_names(self):
        catalog = json.loads((Path.cwd() / CATALOG_PATH).read_text(encoding="utf-8"))
        names = [food["name"] for food in catalog["foods"]]
        self.assertEqual(catalog["food_count"], 82)
        self.assertEqual(len(names), 82)
        self.assertEqual(len(set(names)), 82)
        self.assertTrue(all(food["is_active"] == 1 for food in catalog["foods"]))


if __name__ == "__main__":
    unittest.main()
