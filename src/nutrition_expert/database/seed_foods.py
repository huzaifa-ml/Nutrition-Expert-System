
import sqlite3

from src.nutrition_expert.database.food_manager import (
    add_food,
    set_food_halal_assessment,
)
from src.nutrition_expert.database.db_manager import DatabaseManager


SOURCE_ORGANIZATION = (
    "NWFP Agricultural University, UNICEF, "
    "Government of Pakistan"
)

SOURCE_TITLE = "Food Composition Table for Pakistan (Revised 2001)"

SOURCE_URL = (
    "https://www.fao.org/fileadmin/templates/food_composition/"
    "documents/regional/Book_Food_Composition_Table_for_Pakistan_.pdf"
)

# These are single-ingredient plant foods.
# Corn bread is intentionally excluded until its ingredients are verified.
VERIFIED_VEGETARIAN_FOODS = (
    "Mung bean, raw",
    "Mung bean, cooked",
    "Mash bean, raw",
    "Mash bean, cooked",
    "Pigeon pea, raw",
    "Pigeon pea, cooked",
    "Garden peas, raw",
    "Garden peas, cooked",
    "Mustard leaves",
    "Moongra",
    "Mint leaves",
    "Mushroom",
    "Sweet pepper",
    "Hot pepper",
    "Pumpkin",
    "Tinda",
    "Beetroot",
    "Barley, whole grain flour",
    "Corn, whole grain flour",
    "Broad bean, raw",
    "Broad bean, cooked",
    "Cowpea, raw",
    "Cowpea, cooked",
    "Kidney bean, raw",
    "Kidney bean, cooked",
)

# Values are per 100 g edible portion.
# Source: Food Composition Table for Pakistan (Revised 2001).
# Only nutrients supported by the current database are included.
ADDITIONAL_FOODS = [
    {
        "name": "Broad bean, raw",
        "category": "Legumes",
        "preparation": "Raw, dry seed",
        "nutrition_data": {
            "Energy": 341, "Protein": 25.8, "Total Fat": 1.4,
            "Carbohydrates": 53.2, "Dietary Fiber": 5.8,
        },
    },
    {
        "name": "Broad bean, cooked",
        "category": "Legumes",
        "preparation": "Boiled",
        "nutrition_data": {
            "Energy": 175, "Protein": 14.2, "Total Fat": 1.2,
            "Carbohydrates": 20.9, "Dietary Fiber": 2.7,
        },
    },
    {
        "name": "Cowpea, raw",
        "category": "Legumes",
        "preparation": "Raw, dry seed",
        "nutrition_data": {
            "Energy": 346, "Protein": 22.1, "Total Fat": 1.4,
            "Carbohydrates": 62.2, "Dietary Fiber": 4.2,
        },
    },
    {
        "name": "Cowpea, cooked",
        "category": "Legumes",
        "preparation": "Boiled",
        "nutrition_data": {
            "Energy": 116, "Protein": 9.5, "Total Fat": 0.9,
            "Carbohydrates": 20.3, "Dietary Fiber": 1.6,
        },
    },
    {
        "name": "Kidney bean, raw",
        "category": "Legumes",
        "preparation": "Raw, dry seed",
        "nutrition_data": {
            "Energy": 339, "Protein": 22.0, "Total Fat": 1.6,
            "Carbohydrates": 59.6, "Dietary Fiber": 4.5,
        },
    },
    {
        "name": "Kidney bean, cooked",
        "category": "Legumes",
        "preparation": "Boiled",
        "nutrition_data": {
            "Energy": 154, "Protein": 11.4, "Total Fat": 1.0,
            "Carbohydrates": 25.7, "Dietary Fiber": 1.9,
        },
    },
    {
        "name": "Carp (Catla, Mrigal or Rohu), dorsal, raw",
        "category": "Seafood",
        "preparation": "Dorsal portion, skin on, raw",
        "dietary_type": "non_vegetarian",
        "nutrition_data": {
            "Energy": 104, "Protein": 19.7, "Total Fat": 2.8,
            "Carbohydrates": 0.0, "Dietary Fiber": 0.0,
        },
        "source_organization": "FAO/INFOODS",
        "source_title": "Food Composition Table for Bangladesh (2013)",
        "source_url": (
            "https://www.fao.org/fileadmin/templates/food_composition/"
            "documents/FCT_10_2_14_final_version.pdf"
        ),
    },
    {
        "name": "Mung bean, raw",
        "category": "Legumes",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 337,
            "Protein": 22.5,
            "Total Fat": 1.4,
            "Carbohydrates": 63.8,
            "Dietary Fiber": 3.5,
        },
    },
    {
        "name": "Mung bean, cooked",
        "category": "Legumes",
        "preparation": "Boiled",
        "nutrition_data": {
            "Energy": 120,
            "Protein": 9.2,
            "Total Fat": 0.7,
            "Carbohydrates": 23.4,
            "Dietary Fiber": 1.0,
        },
    },
    {
        "name": "Mash bean, raw",
        "category": "Legumes",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 363,
            "Protein": 23.4,
            "Total Fat": 1.5,
            "Carbohydrates": 62.2,
            "Dietary Fiber": 2.2,
        },
    },
    {
        "name": "Mash bean, cooked",
        "category": "Legumes",
        "preparation": "Boiled",
        "nutrition_data": {
            "Energy": 158,
            "Protein": 10.6,
            "Total Fat": 1.0,
            "Carbohydrates": 22.5,
            "Dietary Fiber": 1.7,
        },
    },
    {
        "name": "Pigeon pea, raw",
        "category": "Legumes",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 345,
            "Protein": 21.0,
            "Total Fat": 1.6,
            "Carbohydrates": 64.6,
            "Dietary Fiber": 1.3,
        },
    },
    {
        "name": "Pigeon pea, cooked",
        "category": "Legumes",
        "preparation": "Boiled",
        "nutrition_data": {
            "Energy": 135,
            "Protein": 8.8,
            "Total Fat": 0.8,
            "Carbohydrates": 17.1,
            "Dietary Fiber": 1.9,
        },
    },
    {
        "name": "Garden peas, raw",
        "category": "Legumes",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 336,
            "Protein": 23.1,
            "Total Fat": 1.2,
            "Carbohydrates": 58.2,
            "Dietary Fiber": 4.8,
        },
    },
    {
        "name": "Garden peas, cooked",
        "category": "Legumes",
        "preparation": "Boiled",
        "nutrition_data": {
            "Energy": 84,
            "Protein": 8.8,
            "Total Fat": 0.6,
            "Carbohydrates": 15.5,
            "Dietary Fiber": 0.5,
        },
    },
    {
        "name": "Mustard leaves",
        "category": "Vegetables",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 55,
            "Protein": 3.7,
            "Total Fat": 0.4,
            "Carbohydrates": 7.3,
            "Dietary Fiber": 1.1,
        },
    },
    {
        "name": "Moongra",
        "category": "Vegetables",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 25,
            "Protein": 2.0,
            "Total Fat": 0.2,
            "Carbohydrates": 4.6,
            "Dietary Fiber": 0.6,
        },
    },
    {
        "name": "Mint leaves",
        "category": "Vegetables",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 38,
            "Protein": 3.2,
            "Total Fat": 0.6,
            "Carbohydrates": 6.6,
            "Dietary Fiber": 1.5,
        },
    },
    {
        "name": "Mushroom",
        "category": "Vegetables",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 16,
            "Protein": 2.8,
            "Total Fat": 0.2,
            "Carbohydrates": 3.3,
            "Dietary Fiber": 0.8,
        },
    },
    {
        "name": "Sweet pepper",
        "category": "Vegetables",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 25,
            "Protein": 1.3,
            "Total Fat": 0.3,
            "Carbohydrates": 4.8,
            "Dietary Fiber": 1.3,
        },
    },
    {
        "name": "Hot pepper",
        "category": "Vegetables",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 35,
            "Protein": 1.8,
            "Total Fat": 0.3,
            "Carbohydrates": 9.3,
            "Dietary Fiber": 2.1,
        },
    },
    {
        "name": "Pumpkin",
        "category": "Vegetables",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 44,
            "Protein": 1.2,
            "Total Fat": 0.2,
            "Carbohydrates": 10.3,
            "Dietary Fiber": 0.9,
        },
    },
    {
        "name": "Tinda",
        "category": "Vegetables",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 23,
            "Protein": 1.9,
            "Total Fat": 0.1,
            "Carbohydrates": 3.6,
            "Dietary Fiber": 0.7,
        },
    },
    {
        "name": "Beetroot",
        "category": "Roots and Tubers",
        "preparation": "Raw",
        "nutrition_data": {
            "Energy": 45,
            "Protein": 1.6,
            "Total Fat": 0.2,
            "Carbohydrates": 9.9,
            "Dietary Fiber": 0.8,
        },
    },
    {
        "name": "Barley, whole grain flour",
        "category": "Cereals",
        "preparation": "Whole grain flour",
        "nutrition_data": {
            "Energy": 339,
            "Protein": 9.6,
            "Total Fat": 2.5,
            "Carbohydrates": 72.6,
            "Dietary Fiber": 5.3,
        },
    },
    {
        "name": "Corn, whole grain flour",
        "category": "Cereals",
        "preparation": "Whole grain flour",
        "nutrition_data": {
            "Energy": 276,
            "Protein": 9.6,
            "Total Fat": 3.2,
            "Carbohydrates": 70.0,
            "Dietary Fiber": 1.8,
        },
    },
    {
        "name": "Corn bread",
        "category": "Cereal Products",
        "preparation": "Baked",
        "nutrition_data": {
            "Energy": 203,
            "Protein": 5.4,
            "Total Fat": 2.5,
            "Carbohydrates": 38.8,
            "Dietary Fiber": 1.2,
        },
    },
]


def get_database_path():
    return DatabaseManager().database_path


def classify_verified_vegetarian_foods():
    """Persist vegetarian classifications for verified plant foods."""

    database_path = get_database_path()

    if not database_path.exists():
        raise FileNotFoundError(
            f"Nutrition database not found: {database_path}"
        )

    placeholders = ", ".join("?" for _ in VERIFIED_VEGETARIAN_FOODS)

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            f"""
            UPDATE foods
            SET dietary_type = 'vegetarian'
            WHERE name IN ({placeholders})
            """,
            VERIFIED_VEGETARIAN_FOODS,
        )


def seed_additional_foods():
    """Insert or update the additional Pakistani food records."""

    for food in ADDITIONAL_FOODS:
        add_food(
            name=food["name"],
            category=food["category"],
            preparation=food["preparation"],
            nutrition_data=food["nutrition_data"],
            source_organization=food.get(
                "source_organization", SOURCE_ORGANIZATION
            ),
            source_title=food.get("source_title", SOURCE_TITLE),
            source_url=food.get("source_url", SOURCE_URL),
            allergens=[],
            basis_grams=100,
            dietary_type=food.get(
                "dietary_type",
                "vegetarian"
                if food["name"] in VERIFIED_VEGETARIAN_FOODS
                else None,
            ),
        )

        if food["name"] in VERIFIED_VEGETARIAN_FOODS:
            assessment_notes = (
                "Single-ingredient plant-origin food. Pakistan Halal "
                "Authority Act 2016, OIC/SMIIC 1:2019, clause 5.1.4: "
                "plant foods are halal except poisonous or harmful plants."
            )
            assessment_source = SOURCE_ORGANIZATION
            assessment_title = (
                "OIC Guidelines for Halal Food - Pakistan Halal Authority "
                "Act 2016, Schedule I"
            )
            assessment_url = (
                "https://pakistancode.gov.pk/pdffiles/"
                "administrator1d376dbb967abb1d9ed2dcb3ae978dbc.pdf"
            )
            connection = sqlite3.connect(get_database_path())
            try:
                row = connection.execute(
                    "SELECT food_id FROM foods WHERE name = ?",
                    (food["name"],),
                ).fetchone()
            finally:
                connection.close()
            if row:
                set_food_halal_assessment(
                    row[0], "verified_halal", assessment_source,
                    assessment_title, assessment_url, assessment_notes,
                )
        elif food["name"] == "Carp (Catla, Mrigal or Rohu), dorsal, raw":
            connection = sqlite3.connect(get_database_path())
            try:
                row = connection.execute(
                    "SELECT food_id FROM foods WHERE name = ?",
                    (food["name"],),
                ).fetchone()
            finally:
                connection.close()
            if row:
                set_food_halal_assessment(
                    row[0], "verified_halal",
                    "Government of Pakistan",
                    "OIC Guidelines for Halal Food - Pakistan Halal Authority Act 2016, Schedule I",
                    "https://pakistancode.gov.pk/pdffiles/administrator1d376dbb967abb1d9ed2dcb3ae978dbc.pdf",
                    "PHA Act 2016 clause 5.1.2 permits scaled fish. FAO cultured-species fact sheets describe cycloid scales on Catla (Catla catla), Mrigal (Cirrhinus mrigala), and Rohu (Labeo rohita). The nutrition entry is the combined Catla/Mrigal/Rohu carp sample, so the product description retains that combined-sample scope. References: https://www.fao.org/fishery/docs/CDrom/aquaculture/I1129m/file/en/en_catla.htm ; https://www.fao.org/fishery/docs/CDrom/aquaculture/I1129m/file/en/en_mrigalcarp.htm ; https://www.fao.org/fishery/docs/DOCUMENT/aquaculture/CulturedSpecies/file/en/en_roholabeo.htm",
                )

    print(f"Added or updated {len(ADDITIONAL_FOODS)} additional foods.")


def seed_foods():
    seed_additional_foods()
    classify_verified_vegetarian_foods()

    print("Food database extension completed.")
    print("Verified plant foods classified as vegetarian.")
    print("Corn bread remains unclassified pending ingredient verification.")


if __name__ == "__main__":
    seed_foods()
