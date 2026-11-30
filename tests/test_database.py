
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.nutrition_expert.database.db_manager import DatabaseManager


class TestDatabaseManager(unittest.TestCase):

    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()

        self.database_path = (
            Path(self.temp_directory.name)
            / "test_data"
            / "nutrition_test.db"
        )

        self.database = DatabaseManager(
            database_path=self.database_path
        )

    def tearDown(self):
        self.temp_directory.cleanup()

    def initialize_database(self):
        self.database.initialize_database()

    def test_custom_database_path(self):
        self.assertEqual(
            self.database.database_path,
            self.database_path
        )

    def test_database_directory_is_created(self):
        self.assertTrue(self.database_path.parent.exists())
        self.assertFalse(self.database_path.exists())

        self.initialize_database()

        self.assertTrue(self.database_path.exists())

    def test_database_tables_are_created(self):
        self.initialize_database()

        expected_tables = {
            "foods",
            "nutrients",
            "sources",
            "food_nutrients",
            "assertions",
            "rules",
            "rule_conditions",
            "rule_actions",
            "user_profiles",
            "user_credentials",
            "user_security_questions",
            "password_recovery_attempts",
            "email_verification_codes",
            "meal_logs",
            "recommendations",
            "allergies",
            "user_allergies",
            "user_dietary_preferences",
            "food_allergens",
        }

        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()

            actual_tables = {
                row["name"] for row in rows
            }

            self.assertTrue(
                expected_tables.issubset(actual_tables),
                f"Missing tables: {expected_tables - actual_tables}"
            )

        finally:
            connection.close()

    def test_repeated_initialization_is_safe(self):
        self.initialize_database()
        self.initialize_database()

        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name = 'foods'
                """
            ).fetchall()

            self.assertEqual(len(rows), 1)

        finally:
            connection.close()

    def test_reinitialization_preserves_existing_data(self):
        self.initialize_database()

        connection = self.database.get_connection()

        try:
            connection.execute(
                """
                INSERT INTO nutrients (name, unit)
                VALUES (?, ?)
                """,
                ("Test Nutrient", "g")
            )

            connection.commit()

        finally:
            connection.close()

        self.initialize_database()

        connection = self.database.get_connection()

        try:
            row = connection.execute(
                """
                SELECT nutrient_id, name, unit
                FROM nutrients
                WHERE name = ?
                """,
                ("Test Nutrient",)
            ).fetchone()

            self.assertIsNotNone(row)
            self.assertEqual(row["name"], "Test Nutrient")
            self.assertEqual(row["unit"], "g")

        finally:
            connection.close()

    def test_foreign_keys_are_enabled(self):
        self.initialize_database()

        connection = self.database.get_connection()

        try:
            result = connection.execute(
                "PRAGMA foreign_keys"
            ).fetchone()

            self.assertEqual(result[0], 1)

        finally:
            connection.close()

    def test_foreign_key_constraints_are_enforced(self):
        self.initialize_database()

        connection = self.database.get_connection()

        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO meal_logs (
                        user_id,
                        food_id,
                        quantity_grams,
                        meal_type,
                        meal_date
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        999999,
                        999999,
                        100,
                        "breakfast",
                        "2026-11-10",
                    )
                )

        finally:
            connection.close()

    def test_required_indexes_are_created(self):
        self.initialize_database()

        expected_indexes = {
            "idx_food_nutrients_nutrient",
            "idx_meal_logs_user_date",
            "idx_meal_logs_food",
            "idx_recommendations_user_date",
            "idx_recommendations_rule",
            "idx_rule_conditions_rule",
            "idx_rule_actions_rule",
            "idx_user_allergies_allergy",
            "idx_user_single_diet_type",
            "idx_food_allergens_allergy",
            "idx_user_credentials_email",
            "idx_user_credentials_username",
            "idx_email_verification_user_purpose",
            "idx_security_questions_user",
            "idx_recovery_attempts_locked_until",
        }

        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'index'
                """
            ).fetchall()

            actual_indexes = {
                row["name"] for row in rows
            }

            self.assertTrue(
                expected_indexes.issubset(actual_indexes),
                f"Missing indexes: {expected_indexes - actual_indexes}"
            )

        finally:
            connection.close()

    def test_database_connection_supports_sqlite_rows(self):
        self.initialize_database()

        connection = self.database.get_connection()

        try:
            row = connection.execute(
                "SELECT 1 AS test_value"
            ).fetchone()

            self.assertEqual(row["test_value"], 1)

        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
