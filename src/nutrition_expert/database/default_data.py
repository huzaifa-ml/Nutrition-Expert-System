"""Populate a brand-new packaged database with the existing reference data."""

from __future__ import annotations

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.database.food_catalog_sync import (
    sync_complete_food_catalog,
)


def seed_default_reference_data(database: DatabaseManager) -> None:
    """Run the repository's supported seed sequence for a fresh app install."""

    from scripts.seed_pakistani_non_vegetarian_foods import seed as seed_pakistani_foods
    from src.nutrition_expert.database.seed_assertions import seed_assertions
    from src.nutrition_expert.database.seed_data import seed_reference_data
    from src.nutrition_expert.database.seed_foods import seed_foods
    from src.nutrition_expert.database.seed_rules import seed_rules

    seed_reference_data()
    seed_foods()
    seed_rules()
    seed_pakistani_foods(database.database_path)
    seed_assertions()
    sync_complete_food_catalog(database)
