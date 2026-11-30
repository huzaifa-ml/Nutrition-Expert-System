
from datetime import date
from math import isfinite

from src.nutrition_expert.database.db_manager import DatabaseManager


VALID_DIETARY_TYPES = {
    "vegetarian",
    "non_vegetarian",
    "unknown",
}


def add_food(
    name,
    category,
    preparation,
    nutrition_data,
    source_organization,
    source_title,
    source_url,
    allergens=None,
    basis_grams=100,
    dietary_type=None,
):
    """
    Insert or update a food and its nutritional information.

    nutrition_data format:
        {"Energy": 155, "Protein": 12.58}

    All nutrient amounts use the specified basis_grams.

    Dietary classification:
        New food without classification -> unknown.
        Existing food without classification -> preserve current value.
        Explicit classification -> insert or update.
    """

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Food name cannot be empty.")

    if not isinstance(nutrition_data, dict) or not nutrition_data:
        raise ValueError("Nutritional data cannot be empty.")

    if (
        isinstance(basis_grams, bool)
        or not isinstance(basis_grams, (int, float))
        or not isfinite(basis_grams)
        or basis_grams <= 0
    ):
        raise ValueError("Basis grams must be a positive finite number.")

    if dietary_type is not None:

        if not isinstance(dietary_type, str):
            raise ValueError("Dietary type must be a string.")

        dietary_type = dietary_type.strip().casefold()

        if dietary_type not in VALID_DIETARY_TYPES:
            raise ValueError(
                f"Invalid dietary type: {dietary_type}"
            )

    allergens = allergens or []

    # Validate nutrient values.
    for nutrient_name, amount in nutrition_data.items():

        if (
            isinstance(amount, bool)
            or not isinstance(amount, (int, float))
        ):
            raise ValueError(f"Invalid amount for {nutrient_name}")

        if not isfinite(amount) or amount < 0:
            raise ValueError(f"Invalid amount for {nutrient_name}")

    database = DatabaseManager()
    connection = database.get_connection()

    try:
        with connection:

            # 1. Find or insert the data source.
            source = connection.execute(
                """
                SELECT source_id
                FROM sources
                WHERE organization = ? AND title = ?
                """,
                (source_organization, source_title)
            ).fetchone()

            if source:
                source_id = source["source_id"]

            else:
                cursor = connection.execute(
                    """
                    INSERT INTO sources
                    (organization, title, url, accessed_date)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        source_organization,
                        source_title,
                        source_url,
                        date.today().isoformat()
                    )
                )

                source_id = cursor.lastrowid

            # 2. Find or insert the food.
            food = connection.execute(
                """
                SELECT food_id, dietary_type
                FROM foods
                WHERE name = ?
                """,
                (name,)
            ).fetchone()

            if food:

                food_id = food["food_id"]

                # Preserve existing classification unless explicitly changed.
                final_dietary_type = (
                    dietary_type
                    if dietary_type is not None
                    else food["dietary_type"]
                )

                connection.execute(
                    """
                    UPDATE foods
                    SET category = ?,
                        preparation = ?,
                        dietary_type = ?
                    WHERE food_id = ?
                    """,
                    (
                        category,
                        preparation,
                        final_dietary_type,
                        food_id
                    )
                )

            else:

                # New foods without classification remain unverified.
                final_dietary_type = (
                    dietary_type
                    if dietary_type is not None
                    else "unknown"
                )

                cursor = connection.execute(
                    """
                    INSERT INTO foods
                    (name, category, preparation, dietary_type)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        name,
                        category,
                        preparation,
                        final_dietary_type
                    )
                )

                food_id = cursor.lastrowid

            # 3. Insert or update nutritional values.
            for nutrient_name, amount in nutrition_data.items():

                nutrient = connection.execute(
                    """
                    SELECT nutrient_id
                    FROM nutrients
                    WHERE name = ?
                    """,
                    (nutrient_name,)
                ).fetchone()

                if nutrient is None:
                    raise ValueError(
                        f"Nutrient not found in database: {nutrient_name}"
                    )

                connection.execute(
                    """
                    INSERT INTO food_nutrients
                    (food_id, nutrient_id, amount, basis_grams, source_id)
                    VALUES (?, ?, ?, ?, ?)

                    ON CONFLICT(food_id, nutrient_id)
                    DO UPDATE SET
                        amount = excluded.amount,
                        basis_grams = excluded.basis_grams,
                        source_id = excluded.source_id
                    """,
                    (
                        food_id,
                        nutrient["nutrient_id"],
                        amount,
                        basis_grams,
                        source_id
                    )
                )

            # 4. Connect the food with its allergens.
            for allergen_name in allergens:

                allergy = connection.execute(
                    """
                    SELECT allergy_id
                    FROM allergies
                    WHERE allergen_name = ?
                    """,
                    (allergen_name,)
                ).fetchone()

                if allergy is None:
                    raise ValueError(
                        f"Allergen not found in database: {allergen_name}"
                    )

                connection.execute(
                    """
                    INSERT OR IGNORE INTO food_allergens
                    (food_id, allergy_id)
                    VALUES (?, ?)
                    """,
                    (food_id, allergy["allergy_id"])
                )

        print(f"Food saved successfully: {name}")
        print(f"Nutrients processed: {len(nutrition_data)}")
        print(f"Dietary type: {final_dietary_type}")
        print(f"Data source: {source_organization}")

    finally:
        connection.close()


# ------------------------------------------------------------
# Evidence-backed food safety classification
# ------------------------------------------------------------

def _get_or_create_evidence_source(
    connection,
    organization,
    title,
    url,
):
    """Create or reuse a source specifically supplied as safety evidence."""

    values = (organization, title, url)

    if not all(isinstance(value, str) and value.strip() for value in values):
        raise ValueError(
            "Evidence organization, title, and URL must all be provided."
        )

    source = connection.execute(
        """
        SELECT source_id
        FROM sources
        WHERE organization = ? AND title = ?
        """,
        (organization.strip(), title.strip()),
    ).fetchone()

    if source is not None:
        return source["source_id"]

    cursor = connection.execute(
        """
        INSERT INTO sources (organization, title, url, accessed_date)
        VALUES (?, ?, ?, ?)
        """,
        (
            organization.strip(),
            title.strip(),
            url.strip(),
            date.today().isoformat(),
        ),
    )
    return cursor.lastrowid


def set_food_halal_assessment(
    food_id,
    status,
    source_organization,
    source_title,
    source_url,
    notes=None,
):
    """Set an evidence-backed halal status for a food.

    Allowed statuses are ``verified_halal`` and ``not_halal``. Unknown foods
    must have no row in food_halal_assessments. A nutrition-data source alone
    must not be used as halal evidence unless it explicitly supports that claim.
    """

    if isinstance(food_id, bool) or not isinstance(food_id, int) or food_id <= 0:
        raise ValueError("Food ID must be a positive integer.")

    if not isinstance(status, str) or status not in {"verified_halal", "not_halal"}:
        raise ValueError("Status must be verified_halal or not_halal.")

    if notes is not None and not isinstance(notes, str):
        raise ValueError("Notes must be text or None.")

    database = DatabaseManager()
    connection = database.get_connection()

    try:
        with connection:
            food = connection.execute(
                "SELECT food_id FROM foods WHERE food_id = ?", (food_id,)
            ).fetchone()
            if food is None:
                raise ValueError(f"Food ID {food_id} does not exist.")

            source_id = _get_or_create_evidence_source(
                connection,
                source_organization,
                source_title,
                source_url,
            )
            connection.execute(
                """
                INSERT INTO food_halal_assessments
                    (food_id, status, source_id, reviewed_at, notes)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(food_id) DO UPDATE SET
                    status = excluded.status,
                    source_id = excluded.source_id,
                    reviewed_at = excluded.reviewed_at,
                    notes = excluded.notes
                """,
                (food_id, status, source_id, date.today().isoformat(), notes),
            )
    finally:
        connection.close()


def set_food_allergen_assessment(
    food_id,
    allergen_name,
    status,
    source_organization,
    source_title,
    source_url,
    notes=None,
):
    """Record verified presence or absence of one allergen in a food.

    Only an evidence-backed ``free_from`` record allows a food through an
    allergy filter. Missing records remain unknown and are excluded.
    """

    if isinstance(food_id, bool) or not isinstance(food_id, int) or food_id <= 0:
        raise ValueError("Food ID must be a positive integer.")
    if not isinstance(allergen_name, str) or not allergen_name.strip():
        raise ValueError("Allergen name must not be empty.")
    if not isinstance(status, str) or status not in {"contains", "free_from"}:
        raise ValueError("Status must be contains or free_from.")
    if notes is not None and not isinstance(notes, str):
        raise ValueError("Notes must be text or None.")

    database = DatabaseManager()
    connection = database.get_connection()

    try:
        with connection:
            food = connection.execute(
                "SELECT food_id FROM foods WHERE food_id = ?", (food_id,)
            ).fetchone()
            if food is None:
                raise ValueError(f"Food ID {food_id} does not exist.")

            allergy = connection.execute(
                """
                SELECT allergy_id FROM allergies
                WHERE allergen_name = ? COLLATE NOCASE
                """,
                (allergen_name.strip(),),
            ).fetchone()
            if allergy is None:
                raise ValueError(f"Unknown allergen: {allergen_name}")

            source_id = _get_or_create_evidence_source(
                connection,
                source_organization,
                source_title,
                source_url,
            )
            allergy_id = allergy["allergy_id"]

            connection.execute(
                """
                INSERT INTO food_allergen_assessments
                    (food_id, allergy_id, status, source_id, reviewed_at, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(food_id, allergy_id) DO UPDATE SET
                    status = excluded.status,
                    source_id = excluded.source_id,
                    reviewed_at = excluded.reviewed_at,
                    notes = excluded.notes
                """,
                (
                    food_id, allergy_id, status, source_id,
                    date.today().isoformat(), notes,
                ),
            )

            if status == "contains":
                connection.execute(
                    """
                    INSERT OR IGNORE INTO food_allergens (food_id, allergy_id)
                    VALUES (?, ?)
                    """,
                    (food_id, allergy_id),
                )
            else:
                connection.execute(
                    """
                    DELETE FROM food_allergens
                    WHERE food_id = ? AND allergy_id = ?
                    """,
                    (food_id, allergy_id),
                )
    finally:
        connection.close()
