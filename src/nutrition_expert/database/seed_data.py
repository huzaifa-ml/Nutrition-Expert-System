
from src.nutrition_expert.database.db_manager import DatabaseManager


def seed_reference_data():
    """Insert the reference nutrients and allergens required by the system."""

    database = DatabaseManager()

    nutrients = [
        ("Energy", "kcal"),
        ("Protein", "g"),
        ("Carbohydrates", "g"),
        ("Total Fat", "g"),
        ("Dietary Fiber", "g"),
        ("Total Sugars", "g"),
        ("Saturated Fat", "g"),
        ("Sodium", "mg"),
        ("Calcium", "mg"),
        ("Iron", "mg"),
        ("Potassium", "mg"),
        ("Vitamin C", "mg"),
        ("Vitamin A", "µg RAE"),
        ("Vitamin D", "µg"),
        ("Vitamin E", "mg"),
        ("Vitamin K", "µg"),
        ("Vitamin B1", "mg"),
        ("Vitamin B2", "mg"),
        ("Vitamin B3", "mg"),
        ("Vitamin B6", "mg"),
        ("Vitamin B12", "µg"),
        ("Folate", "µg"),
        ("Magnesium", "mg"),
        ("Phosphorus", "mg"),
        ("Zinc", "mg"),
        ("Copper", "mg"),
        ("Manganese", "mg"),
        ("Selenium", "µg"),
        ("Cholesterol", "mg"),
    ]

    allergies = [
        ("Peanuts", "Legumes"),
        ("Milk", "Dairy"),
        ("Eggs", "Animal Products"),
        ("Tree Nuts", "Nuts"),
        ("Wheat", "Grains"),
        ("Soy", "Legumes"),
        ("Fish", "Seafood"),
        ("Shellfish", "Seafood"),
        ("Sesame", "Seeds"),
    ]

    connection = database.get_connection()

    try:
        with connection:
            connection.executemany(
                """
                INSERT OR IGNORE INTO nutrients (name, unit)
                VALUES (?, ?)
                """,
                nutrients,
            )

            connection.executemany(
                """
                INSERT OR IGNORE INTO allergies
                    (allergen_name, category)
                VALUES (?, ?)
                """,
                allergies,
            )

        print("Reference data inserted successfully.")
        print(f"Nutrients processed: {len(nutrients)}")
        print(f"Allergens processed: {len(allergies)}")

    finally:
        connection.close()


if __name__ == "__main__":
    seed_reference_data()
