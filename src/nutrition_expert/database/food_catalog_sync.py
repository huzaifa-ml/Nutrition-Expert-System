"""Idempotently merge the bundled, sourced food catalogue into SQLite."""

from __future__ import annotations

import json
from pathlib import Path

from src.nutrition_expert.core.app_paths import resource_root
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.database.seed_assertions import (
    seed_food_nutrient_assertions,
)


CATALOG_PATH = Path("assets") / "data" / "complete_food_catalog.json"


def _source_id(connection, source, source_cache):
    if source is None:
        return None

    key = (source["organization"], source["title"])
    if key in source_cache:
        return source_cache[key]

    row = connection.execute(
        """
        SELECT source_id
        FROM sources
        WHERE organization = ? AND title = ?
        ORDER BY source_id
        LIMIT 1
        """,
        key,
    ).fetchone()
    if row:
        source_cache[key] = row["source_id"]
        return row["source_id"]

    cursor = connection.execute(
        """
        INSERT INTO sources (organization, title, url, accessed_date)
        VALUES (?, ?, ?, ?)
        """,
        (
            source["organization"],
            source["title"],
            source.get("url"),
            source.get("accessed_date"),
        ),
    )
    source_cache[key] = cursor.lastrowid
    return cursor.lastrowid


def _load_catalog():
    path = resource_root() / CATALOG_PATH
    with path.open("r", encoding="utf-8") as catalog_file:
        catalog = json.load(catalog_file)

    foods = catalog.get("foods", [])
    if catalog.get("food_count") != 82 or len(foods) != 82:
        raise ValueError("The bundled reference food catalogue must contain 82 foods.")

    names = [food["name"] for food in foods]
    if len(set(names)) != len(names):
        raise ValueError("The bundled reference food catalogue has duplicate names.")

    return catalog


def sync_complete_food_catalog(database: DatabaseManager | None = None) -> dict:
    """Insert missing reference facts and activate all foods without overwrites.

    Existing food details and existing nutrient, source, allergen, and safety
    records are retained. Missing sourced facts are added. The explicit
    catalogue policy is that every food row, including user-added rows, remains
    active and available to the app's normal dietary and safety filters.
    """

    database = database or DatabaseManager()
    catalog = _load_catalog()
    connection = database.get_connection()
    source_cache = {}
    added_foods = 0
    added_nutrients = 0
    added_food_allergens = 0
    added_assessments = 0

    try:
        with connection:
            for nutrient in catalog["nutrients"]:
                connection.execute(
                    "INSERT OR IGNORE INTO nutrients (name, unit) VALUES (?, ?)",
                    (nutrient["name"], nutrient["unit"]),
                )

            allergy_ids = {}
            for allergen in catalog["allergens"]:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO allergies (allergen_name, category)
                    VALUES (?, ?)
                    """,
                    (allergen["name"], allergen["category"]),
                )
                row = connection.execute(
                    "SELECT allergy_id FROM allergies WHERE allergen_name = ?",
                    (allergen["name"],),
                ).fetchone()
                allergy_ids[allergen["name"]] = row["allergy_id"]

            nutrient_ids = {
                row["name"]: row["nutrient_id"]
                for row in connection.execute(
                    "SELECT nutrient_id, name FROM nutrients"
                )
            }

            for food in catalog["foods"]:
                existing = connection.execute(
                    "SELECT food_id FROM foods WHERE name = ?",
                    (food["name"],),
                ).fetchone()
                if existing:
                    food_id = existing["food_id"]
                else:
                    cursor = connection.execute(
                        """
                        INSERT INTO foods
                            (name, category, preparation, is_active, dietary_type)
                        VALUES (?, ?, ?, 1, ?)
                        """,
                        (
                            food["name"],
                            food["category"],
                            food["preparation"],
                            food["dietary_type"],
                        ),
                    )
                    food_id = cursor.lastrowid
                    added_foods += 1

                for nutrient in food["nutrients"]:
                    source_id = _source_id(
                        connection,
                        nutrient.get("source"),
                        source_cache,
                    )
                    cursor = connection.execute(
                        """
                        INSERT OR IGNORE INTO food_nutrients
                            (food_id, nutrient_id, amount, basis_grams, source_id)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            food_id,
                            nutrient_ids[nutrient["name"]],
                            nutrient["amount"],
                            nutrient["basis_grams"],
                            source_id,
                        ),
                    )
                    added_nutrients += cursor.rowcount

                for allergen_name in food["allergens"]:
                    cursor = connection.execute(
                        """
                        INSERT OR IGNORE INTO food_allergens (food_id, allergy_id)
                        VALUES (?, ?)
                        """,
                        (food_id, allergy_ids[allergen_name]),
                    )
                    added_food_allergens += cursor.rowcount

                for assessment in food["allergen_assessments"]:
                    source_id = _source_id(
                        connection,
                        assessment.get("source"),
                        source_cache,
                    )
                    if source_id is None:
                        raise ValueError(
                            f"Allergen assessment for {food['name']} has no source."
                        )
                    cursor = connection.execute(
                        """
                        INSERT OR IGNORE INTO food_allergen_assessments
                            (food_id, allergy_id, status, source_id, reviewed_at, notes)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            food_id,
                            allergy_ids[assessment["allergen"]],
                            assessment["status"],
                            source_id,
                            assessment["reviewed_at"],
                            assessment.get("notes"),
                        ),
                    )
                    added_assessments += cursor.rowcount

                assessment = food["halal_assessment"]
                if assessment is not None:
                    source_id = _source_id(
                        connection,
                        assessment.get("source"),
                        source_cache,
                    )
                    if source_id is None:
                        raise ValueError(
                            f"Halal assessment for {food['name']} has no source."
                        )
                    cursor = connection.execute(
                        """
                        INSERT OR IGNORE INTO food_halal_assessments
                            (food_id, status, source_id, reviewed_at, notes)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            food_id,
                            assessment["status"],
                            source_id,
                            assessment["reviewed_at"],
                            assessment.get("notes"),
                        ),
                    )
                    added_assessments += cursor.rowcount

            activated_foods = connection.execute(
                """
                UPDATE foods
                SET is_active = 1
                WHERE is_active IS NULL OR is_active != 1
                """
            ).rowcount

            if added_nutrients:
                seed_food_nutrient_assertions(connection)

        return {
            "food_count": connection.execute(
                "SELECT COUNT(*) FROM foods"
            ).fetchone()[0],
            "active_food_count": connection.execute(
                "SELECT COUNT(*) FROM foods WHERE is_active = 1"
            ).fetchone()[0],
            "inactive_food_count": connection.execute(
                "SELECT COUNT(*) FROM foods WHERE is_active != 1 OR is_active IS NULL"
            ).fetchone()[0],
            "added_foods": added_foods,
            "added_nutrients": added_nutrients,
            "added_food_allergens": added_food_allergens,
            "added_assessments": added_assessments,
            "activated_foods": activated_foods,
        }
    finally:
        connection.close()
