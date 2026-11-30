"""Add sourced Pakistani non-vegetarian foods without modifying existing rows.

This is intentionally additive and idempotent. Foods already present by exact
name are skipped; existing foods, nutrients, and assessments are never updated.
Run from the project root with:

    .venv\\Scripts\\python.exe scripts\\seed_pakistani_non_vegetarian_foods.py
"""

from datetime import date
from pathlib import Path
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.nutrition_expert.database.db_manager import DatabaseManager


FAO_URL = (
    "https://www.fao.org/fileadmin/templates/food_composition/"
    "documents/FCT_10_2_14_final_version.pdf"
)
FAO_ORGANIZATION = "Food and Agriculture Organization of the United Nations"
FAO_TITLE = "Food Composition Table for Bangladesh (2013), pages 97 and 104"

PHA_URL = (
    "https://pakistancode.gov.pk/pdffiles/"
    "administrator1d376dbb967abb1d9ed2dcb3ae978dbc.pdf"
)
PHA_ORGANIZATION = "Government of Pakistan"
PHA_TITLE = "Pakistan Halal Authority Act, 2016, Schedule I"

# Values are per 100 g edible portion. The values below are the main values in
# FAO FCT tables 9 (fish/seafood, printed p. 97) and 10 (meat/poultry, p. 104).
# Only nutrients supported by the existing app's nutrient catalogue are stored.
# Format: name, category, preparation, energy kcal, protein g, fat g,
#         available carbohydrate g, total dietary fibre g, FAO table code.
FOODS = [
    ("Beef liver, raw", "Meat and Poultry", "Raw", 130, 20.4, 3.6, 3.9, 0, "10_0001"),
    ("Beef, lean, boneless, raw", "Meat and Poultry", "Lean boneless meat, raw", 103, 20.7, 2.3, 0, 0, "10_0002"),
    ("Beef, 15-20% fat, boneless, raw", "Meat and Poultry", "Boneless meat, raw; 15-20% fat", 207, 19.7, 14.2, 0, 0, "10_0003"),
    ("Beef mince, lean, raw", "Meat and Poultry", "Lean mince, raw", 126, 20.3, 5.0, 0, 0, "10_0004"),
    ("Buffalo meat, raw", "Meat and Poultry", "Raw", 95, 19.4, 1.9, 0, 0, "10_0005"),
    ("Chicken breast, without skin, raw", "Meat and Poultry", "Breast, skin removed, raw", 106, 22.3, 1.8, 0, 0, "10_0006"),
    ("Chicken leg, without skin, raw", "Meat and Poultry", "Leg, skin removed, raw", 128, 19.2, 5.7, 0, 0, "10_0007"),
    ("Chicken liver, raw", "Meat and Poultry", "Raw", 114, 16.9, 4.8, 0.7, 0, "10_0008"),
    ("Duck meat, raw", "Meat and Poultry", "Raw", 130, 21.6, 4.8, 0, 0, "10_0009"),
    ("Goat meat, lean, raw", "Meat and Poultry", "Lean meat, raw", 118, 21.4, 3.6, 0, 0, "10_0011"),
    ("Mutton, moderately fat, raw", "Meat and Poultry", "Meat, moderately fat, raw", 196, 18.5, 13.5, 0, 0, "10_0012"),
    ("Mutton liver, raw", "Meat and Poultry", "Liver, raw", 150, 19.3, 7.5, 1.3, 0, "10_0013"),
    ("Pigeon meat, raw", "Meat and Poultry", "Raw", 137, 23.3, 4.9, 0, 0, "10_0014"),
    ("Prawn, monsoon river, raw", "Seafood", "Edible portion, raw", 79, 18.2, 0.7, 0, 0, "09_0058"),
    ("Rohu, river, raw", "Seafood", "River fish, raw", 90, 16.6, 2.7, 0, 0, "09_0059"),
    ("Rohu, boneless, raw", "Seafood", "Boneless edible portion, raw", 105, 20.6, 2.6, 0, 0, "09_0060"),
    ("Shrimp, speckled, raw", "Seafood", "Raw", 81, 17.0, 1.4, 0, 0, "09_0061"),
    ("Silver carp, boneless, raw", "Seafood", "Boneless edible portion, raw", 123, 17.5, 6.0, 0, 0, "09_0062"),
    ("Silver needle fish, raw", "Seafood", "Eyes included, raw", 94, 16.6, 3.1, 0, 0, "09_0063"),
    ("Spotted snakehead, raw", "Seafood", "Raw", 91, 17.3, 2.4, 0, 0, "09_0064"),
    ("Stinging catfish, raw", "Seafood", "Raw", 101, 17.2, 3.5, 0, 0, "09_0065"),
    ("Stone roller fish, raw", "Seafood", "Raw", 97, 15.3, 3.9, 0, 0, "09_0066"),
    ("Striped snakehead, raw", "Seafood", "Raw", 101, 17.7, 3.3, 0, 0, "09_0067"),
    ("Tilapia, boneless, raw", "Seafood", "Boneless edible portion, raw", 110, 20.8, 3.0, 0, 0, "09_0068"),
    ("Tuna, boneless, raw", "Seafood", "Boneless edible portion, raw", 118, 25.0, 2.0, 0, 0, "09_0069"),
    ("Walking catfish, boneless, raw", "Seafood", "Boneless edible portion, raw", 103, 15.6, 4.6, 0, 0, "09_0070"),
]


def _source_id(connection, organization, title, url):
    row = connection.execute(
        "SELECT source_id FROM sources WHERE organization = ? AND title = ?",
        (organization, title),
    ).fetchone()
    if row:
        return row["source_id"]
    cursor = connection.execute(
        "INSERT INTO sources (organization, title, url, accessed_date) VALUES (?, ?, ?, ?)",
        (organization, title, url, date.today().isoformat()),
    )
    return cursor.lastrowid


def seed(database_path=None):
    """Insert only absent foods, returning new/skipped records and totals."""
    database = DatabaseManager(database_path)
    connection = database.get_connection()
    inserted = []
    skipped = []
    try:
        with connection:
            # Do not add sources unless at least one food is genuinely missing.
            missing = [
                entry for entry in FOODS
                if connection.execute(
                    "SELECT 1 FROM foods WHERE name = ?", (entry[0],)
                ).fetchone() is None
            ]
            if not missing:
                return {"inserted": inserted, "skipped": [x[0] for x in FOODS]}

            nutrition_source_id = _source_id(
                connection, FAO_ORGANIZATION, FAO_TITLE, FAO_URL
            )
            halal_source_id = _source_id(
                connection, PHA_ORGANIZATION, PHA_TITLE, PHA_URL
            )
            nutrient_ids = {
                row["name"]: row["nutrient_id"]
                for row in connection.execute(
                    "SELECT nutrient_id, name FROM nutrients"
                )
            }
            amounts = ("Energy", "Protein", "Total Fat", "Carbohydrates", "Dietary Fiber")

            for entry in FOODS:
                name, category, preparation, energy, protein, fat, carbs, fiber, code = entry
                # Re-check inside the transaction; exact-name duplicates are skipped.
                if connection.execute(
                    "SELECT 1 FROM foods WHERE name = ?", (name,)
                ).fetchone():
                    skipped.append(name)
                    continue

                cursor = connection.execute(
                    """INSERT INTO foods (name, category, preparation, dietary_type)
                       VALUES (?, ?, ?, 'non_vegetarian')""",
                    (name, category, preparation),
                )
                food_id = cursor.lastrowid
                values = (energy, protein, fat, carbs, fiber)
                for nutrient_name, amount in zip(amounts, values):
                    connection.execute(
                        """INSERT INTO food_nutrients
                           (food_id, nutrient_id, amount, basis_grams, source_id)
                           VALUES (?, ?, ?, 100, ?)""",
                        (food_id, nutrient_ids[nutrient_name], amount, nutrition_source_id),
                    )

                # The Pakistan Halal Authority Act explicitly includes shrimp.
                # For mammal/poultry products, a permissible species alone does
                # not establish compliant slaughter/supply-chain provenance, so
                # those assessments are deliberately left unknown.
                if code == "09_0061":
                    connection.execute(
                        """INSERT INTO food_halal_assessments
                           (food_id, status, source_id, reviewed_at, notes)
                           VALUES (?, 'verified_halal', ?, ?, ?)""",
                        (
                            food_id,
                            halal_source_id,
                            date.today().isoformat(),
                            "The Pakistan Halal Authority Act, Schedule I, lists shrimp as halal. Species-level assessment; verify handling and preparation for a specific product.",
                        ),
                    )
                inserted.append({"name": name, "category": category, "code": code})
        return {"inserted": inserted, "skipped": skipped}
    finally:
        connection.close()


if __name__ == "__main__":
    result = seed()
    print(f"Inserted: {len(result['inserted'])}")
    print(f"Skipped existing names: {len(result['skipped'])}")
    for item in result["inserted"]:
        print(f"  {item['category']}: {item['name']} [{item['code']}]")
