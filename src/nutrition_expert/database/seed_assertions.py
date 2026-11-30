
from datetime import date

from src.nutrition_expert.database.db_manager import DatabaseManager


# ============================================================
# SOURCE REFERENCES
# ============================================================

WHO_TITLE = "WHO Healthy Diet Fact Sheet, 26 January 2026"
WHO_URL = "https://www.who.int/news-room/fact-sheets/detail/healthy-diet"

NASEM_TITLE = (
    "National Academies Dietary Reference Intakes, "
    "Appendix J Summary Tables, 2019"
)
NASEM_URL = "https://www.nationalacademies.org/read/25353/chapter/28"

NASEM_ADOLESCENT_TITLE = (
    "Dietary Reference Intakes for Individuals Aged 4-18 Years"
)
NASEM_ADOLESCENT_URL = "https://www.ncbi.nlm.nih.gov/books/NBK214999/"

IRON_TITLE = "NIH Office of Dietary Supplements: Iron Fact Sheet for Health Professionals"
IRON_URL = "https://ods.od.nih.gov/factsheets/iron-HealthProfessional/"

CALCIUM_TITLE = "NIH Office of Dietary Supplements: Calcium Fact Sheet for Health Professionals"
CALCIUM_URL = "https://ods.od.nih.gov/factsheets/Calcium-HealthProfessional/"

VITAMIN_C_TITLE = "NIH Office of Dietary Supplements: Vitamin C Fact Sheet for Health Professionals"
VITAMIN_C_URL = "https://ods.od.nih.gov/factsheets/VitaminC-HealthProfessional/"


# ============================================================
# SOURCE MANAGEMENT
# ============================================================

def get_or_create_source(connection, organization, title, url):
    """Return an existing source or create it."""

    row = connection.execute(
        """
        SELECT source_id
        FROM sources
        WHERE organization = ? AND title = ?
        LIMIT 1
        """,
        (organization, title)
    ).fetchone()

    if row:
        return row["source_id"]

    cursor = connection.execute(
        """
        INSERT INTO sources
        (organization, title, url, accessed_date)
        VALUES (?, ?, ?, ?)
        """,
        (organization, title, url, date.today().isoformat())
    )

    return cursor.lastrowid


def insert_assertion(
    connection,
    subject,
    predicate,
    object_value,
    value,
    unit,
    category,
    source_id
):
    """Insert an assertion only if the same assertion does not exist."""

    existing = connection.execute(
        """
        SELECT assertion_id
        FROM assertions
        WHERE subject = ?
          AND predicate = ?
          AND object IS ?
          AND value IS ?
          AND unit IS ?
          AND category = ?
          AND source_id IS ?
        LIMIT 1
        """,
        (
            subject,
            predicate,
            object_value,
            value,
            unit,
            category,
            source_id
        )
    ).fetchone()

    if existing:
        return False

    connection.execute(
        """
        INSERT INTO assertions
        (
            subject,
            predicate,
            object,
            value,
            unit,
            category,
            source_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            subject,
            predicate,
            object_value,
            value,
            unit,
            category,
            source_id
        )
    )

    return True


# ============================================================
# FOOD NUTRIENT ASSERTIONS
# ============================================================

def seed_food_nutrient_assertions(connection):
    """
    Convert existing food_nutrients records into assertions.

    Every assertion retains the source_id of its original
    food_nutrients record.
    """

    rows = connection.execute(
        """
        SELECT
            f.name AS food_name,
            n.name AS nutrient_name,
            fn.amount,
            fn.basis_grams,
            n.unit,
            fn.source_id
        FROM food_nutrients fn
        JOIN foods f
            ON f.food_id = fn.food_id
        JOIN nutrients n
            ON n.nutrient_id = fn.nutrient_id
        ORDER BY f.name, n.name
        """
    ).fetchall()

    inserted = 0
    skipped_without_source = 0

    for row in rows:

        if row["source_id"] is None:
            skipped_without_source += 1
            continue

        basis = row["basis_grams"]
        predicate = f"contains_nutrient_per_{basis:g}g"

        was_inserted = insert_assertion(
            connection=connection,
            subject=row["food_name"],
            predicate=predicate,
            object_value=row["nutrient_name"],
            value=row["amount"],
            unit=row["unit"],
            category="food_nutrient",
            source_id=row["source_id"]
        )

        if was_inserted:
            inserted += 1

    print("\nFood nutrient assertions:")
    print("Inserted:", inserted)
    print("Missing source references:", skipped_without_source)

    return inserted


# ============================================================
# WHO DIETARY GUIDELINES
# ============================================================

def get_dietary_guidelines():
    """
    WHO recommendations.

    Values are stored with their population and comparison
    expressed in the predicate or object.
    """

    return [
        (
            "Adults",
            "carbohydrate_energy_percentage_minimum",
            "Total daily energy",
            45,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "carbohydrate_energy_percentage_maximum",
            "Total daily energy",
            75,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "People older than 10 years",
            "fruit_and_vegetable_intake_minimum",
            "Daily intake",
            400,
            "g/day",
            "dietary_guideline",
            "WHO"
        ),
        (
            "People older than 10 years",
            "dietary_fiber_intake_minimum",
            "Daily intake",
            25,
            "g/day",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "free_sugar_energy_percentage_below",
            "Total daily energy",
            10,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "free_sugar_energy_percentage_ideal_maximum",
            "Total daily energy",
            5,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "total_fat_energy_percentage_maximum",
            "Total daily energy",
            30,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "saturated_fat_energy_percentage_maximum",
            "Total daily energy",
            10,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "trans_fat_energy_percentage_maximum",
            "Total daily energy",
            1,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "salt_intake_below",
            "Daily intake",
            5,
            "g/day",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "sodium_intake_below",
            "Daily intake",
            2000,
            "mg/day",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "potassium_intake_minimum",
            "Daily intake",
            3510,
            "mg/day",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "protein_energy_percentage_general_minimum",
            "Total daily energy",
            10,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "protein_energy_percentage_general_maximum",
            "Total daily energy",
            15,
            "%",
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "preferred_carbohydrate_sources",
            "Recommended food groups",
            None,
            None,
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "healthy_diet_principles",
            "Core principles",
            None,
            None,
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "healthy_diet_food_foundation",
            "Preferred food pattern",
            None,
            None,
            "dietary_guideline",
            "WHO"
        ),
        (
            "Adults",
            "preferred_fat_type",
            "Dietary fat quality",
            None,
            None,
            "dietary_guideline",
            "WHO"
        )
    ]


# ============================================================
# NATIONAL ACADEMIES REFERENCE VALUES: AGES 19-30
# ============================================================

def get_national_academies_references():
    """
    National Academies DRI reference values.

    These values apply to healthy adults aged 19-30 years.
    They are not universal targets for every individual.
    """

    return [
        (
            "Males aged 19-30 years",
            "recommended_total_water",
            "Total water from beverages and food",
            3.7,
            "L/day",
            "dietary_reference_intake",
            "NASEM"
        ),
        (
            "Males aged 19-30 years",
            "recommended_carbohydrate_intake",
            "Daily carbohydrate intake",
            130,
            "g/day",
            "dietary_reference_intake",
            "NASEM"
        ),
        (
            "Males aged 19-30 years",
            "recommended_total_fiber_intake",
            "Daily total fiber intake",
            38,
            "g/day",
            "dietary_reference_intake",
            "NASEM"
        ),
        (
            "Males aged 19-30 years",
            "recommended_protein_intake",
            "Daily protein reference intake",
            56,
            "g/day",
            "dietary_reference_intake",
            "NASEM"
        ),
        (
            "Females aged 19-30 years",
            "recommended_total_water",
            "Total water from beverages and food",
            2.7,
            "L/day",
            "dietary_reference_intake",
            "NASEM"
        ),
        (
            "Females aged 19-30 years",
            "recommended_carbohydrate_intake",
            "Daily carbohydrate intake",
            130,
            "g/day",
            "dietary_reference_intake",
            "NASEM"
        ),
        (
            "Females aged 19-30 years",
            "recommended_total_fiber_intake",
            "Daily total fiber intake",
            25,
            "g/day",
            "dietary_reference_intake",
            "NASEM"
        ),
        (
            "Females aged 19-30 years",
            "recommended_protein_intake",
            "Daily protein reference intake",
            46,
            "g/day",
            "dietary_reference_intake",
            "NASEM"
        )
    ]


# ============================================================
# NATIONAL ACADEMIES REFERENCE VALUES: AGES 14-18
# ============================================================

def get_adolescent_reference_values():
    """
    DRI reference values for ages 14-18.

    The application accepts adults from age 18 onward.
    Therefore, these values provide the correct reference
    group for an 18-year-old user.
    """

    return [
        (
            "Males aged 14-18 years",
            "recommended_total_water",
            "Total water from beverages and food",
            3.3,
            "L/day",
            "dietary_reference_intake",
            "NASEM_ADOLESCENT"
        ),
        (
            "Males aged 14-18 years",
            "recommended_carbohydrate_intake",
            "Daily carbohydrate intake",
            130,
            "g/day",
            "dietary_reference_intake",
            "NASEM_ADOLESCENT"
        ),
        (
            "Males aged 14-18 years",
            "recommended_total_fiber_intake",
            "Daily total fiber intake",
            38,
            "g/day",
            "dietary_reference_intake",
            "NASEM_ADOLESCENT"
        ),
        (
            "Males aged 14-18 years",
            "recommended_protein_intake",
            "Daily protein reference intake",
            52,
            "g/day",
            "dietary_reference_intake",
            "NASEM_ADOLESCENT"
        ),
        (
            "Females aged 14-18 years",
            "recommended_total_water",
            "Total water from beverages and food",
            2.3,
            "L/day",
            "dietary_reference_intake",
            "NASEM_ADOLESCENT"
        ),
        (
            "Females aged 14-18 years",
            "recommended_carbohydrate_intake",
            "Daily carbohydrate intake",
            130,
            "g/day",
            "dietary_reference_intake",
            "NASEM_ADOLESCENT"
        ),
        (
            "Females aged 14-18 years",
            "recommended_total_fiber_intake",
            "Daily total fiber intake",
            26,
            "g/day",
            "dietary_reference_intake",
            "NASEM_ADOLESCENT"
        ),
        (
            "Females aged 14-18 years",
            "recommended_protein_intake",
            "Daily protein reference intake",
            46,
            "g/day",
            "dietary_reference_intake",
            "NASEM_ADOLESCENT"
        )
    ]


# ============================================================
# NIH IRON REFERENCE VALUES
# ============================================================

def get_iron_reference_values():
    """
    NIH iron RDA reference values.

    Vegetarian iron adjustment is represented separately
    through the 1.8 multiplier. It is not a separate RDA
    published as a fixed value for every vegetarian.
    """

    return [
        (
            "Males aged 14-18 years",
            "recommended_iron_intake",
            "Daily iron intake",
            11,
            "mg/day",
            "dietary_reference_intake",
            "NIH_IRON"
        ),
        (
            "Females aged 14-18 years",
            "recommended_iron_intake",
            "Daily iron intake",
            15,
            "mg/day",
            "dietary_reference_intake",
            "NIH_IRON"
        ),
        (
            "Males aged 19-50 years",
            "recommended_iron_intake",
            "Daily iron intake",
            8,
            "mg/day",
            "dietary_reference_intake",
            "NIH_IRON"
        ),
        (
            "Females aged 19-50 years",
            "recommended_iron_intake",
            "Daily iron intake",
            18,
            "mg/day",
            "dietary_reference_intake",
            "NIH_IRON"
        ),
        (
            "Males aged 51 years and older",
            "recommended_iron_intake",
            "Daily iron intake",
            8,
            "mg/day",
            "dietary_reference_intake",
            "NIH_IRON"
        ),
        (
            "Females aged 51 years and older",
            "recommended_iron_intake",
            "Daily iron intake",
            8,
            "mg/day",
            "dietary_reference_intake",
            "NIH_IRON"
        ),
        (
            "Vegetarian adults",
            "iron_bioavailability_adjustment_factor",
            "Adjustment factor compared with standard iron RDA",
            1.8,
            "multiplier",
            "dietary_reference_intake",
            "NIH_IRON"
        )
    ]


# ============================================================
# NIH CALCIUM REFERENCE VALUES
# ============================================================

def get_calcium_reference_values():
    """NIH calcium RDA reference values."""

    return [
        (
            "Males aged 14-18 years",
            "recommended_calcium_intake",
            "Daily calcium intake",
            1300,
            "mg/day",
            "dietary_reference_intake",
            "NIH_CALCIUM"
        ),
        (
            "Females aged 14-18 years",
            "recommended_calcium_intake",
            "Daily calcium intake",
            1300,
            "mg/day",
            "dietary_reference_intake",
            "NIH_CALCIUM"
        ),
        (
            "Males aged 19-50 years",
            "recommended_calcium_intake",
            "Daily calcium intake",
            1000,
            "mg/day",
            "dietary_reference_intake",
            "NIH_CALCIUM"
        ),
        (
            "Females aged 19-50 years",
            "recommended_calcium_intake",
            "Daily calcium intake",
            1000,
            "mg/day",
            "dietary_reference_intake",
            "NIH_CALCIUM"
        ),
        (
            "Males aged 51-70 years",
            "recommended_calcium_intake",
            "Daily calcium intake",
            1000,
            "mg/day",
            "dietary_reference_intake",
            "NIH_CALCIUM"
        ),
        (
            "Females aged 51-70 years",
            "recommended_calcium_intake",
            "Daily calcium intake",
            1200,
            "mg/day",
            "dietary_reference_intake",
            "NIH_CALCIUM"
        )
    ]


# ============================================================
# NIH VITAMIN C REFERENCE VALUES
# ============================================================

def get_vitamin_c_reference_values():
    """NIH vitamin C RDA reference values."""

    return [
        (
            "Males aged 14-18 years",
            "recommended_vitamin_c_intake",
            "Daily vitamin C intake",
            75,
            "mg/day",
            "dietary_reference_intake",
            "NIH_VITAMIN_C"
        ),
        (
            "Females aged 14-18 years",
            "recommended_vitamin_c_intake",
            "Daily vitamin C intake",
            65,
            "mg/day",
            "dietary_reference_intake",
            "NIH_VITAMIN_C"
        ),
        (
            "Males aged 19 years and older",
            "recommended_vitamin_c_intake",
            "Daily vitamin C intake",
            90,
            "mg/day",
            "dietary_reference_intake",
            "NIH_VITAMIN_C"
        ),
        (
            "Females aged 19 years and older",
            "recommended_vitamin_c_intake",
            "Daily vitamin C intake",
            75,
            "mg/day",
            "dietary_reference_intake",
            "NIH_VITAMIN_C"
        )
    ]


# ============================================================
# GUIDELINE ASSERTION SEEDING
# ============================================================

def seed_guideline_assertions(connection):
    """
    Insert WHO, National Academies and NIH assertions.

    All reference assertions retain their corresponding
    source_id. Insertion is idempotent.
    """

    source_ids = {
        "WHO": get_or_create_source(
            connection,
            "World Health Organization",
            WHO_TITLE,
            WHO_URL
        ),
        "NASEM": get_or_create_source(
            connection,
            "National Academies of Sciences, Engineering, and Medicine",
            NASEM_TITLE,
            NASEM_URL
        ),
        "NASEM_ADOLESCENT": get_or_create_source(
            connection,
            "National Academies of Sciences, Engineering, and Medicine",
            NASEM_ADOLESCENT_TITLE,
            NASEM_ADOLESCENT_URL
        ),
        "NIH_IRON": get_or_create_source(
            connection,
            "National Institutes of Health, Office of Dietary Supplements",
            IRON_TITLE,
            IRON_URL
        ),
        "NIH_CALCIUM": get_or_create_source(
            connection,
            "National Institutes of Health, Office of Dietary Supplements",
            CALCIUM_TITLE,
            CALCIUM_URL
        ),
        "NIH_VITAMIN_C": get_or_create_source(
            connection,
            "National Institutes of Health, Office of Dietary Supplements",
            VITAMIN_C_TITLE,
            VITAMIN_C_URL
        )
    }

    inserted = 0

    # WHO assertions
    for fact in get_dietary_guidelines():

        subject, predicate, object_value, value, unit, category, source = fact

        if predicate == "preferred_carbohydrate_sources":
            object_value = (
                "Whole grains, vegetables, fruits and pulses"
            )

        elif predicate == "healthy_diet_principles":
            object_value = (
                "Adequacy, balance, moderation and diversity"
            )

        elif predicate == "healthy_diet_food_foundation":
            object_value = (
                "A variety of minimally processed and "
                "unprocessed foods low in unhealthy fats, "
                "free sugars and sodium"
            )

        elif predicate == "preferred_fat_type":
            object_value = (
                "Unsaturated fats are preferable to saturated "
                "and trans fats"
            )

        if insert_assertion(
            connection,
            subject,
            predicate,
            object_value,
            value,
            unit,
            category,
            source_ids[source]
        ):
            inserted += 1

    # National Academies adult assertions
    reference_groups = [
        get_national_academies_references(),
        get_adolescent_reference_values()
    ]

    for reference_group in reference_groups:
        for fact in reference_group:

            subject, predicate, object_value, value, unit, category, source = fact

            if insert_assertion(
                connection,
                subject,
                predicate,
                object_value,
                value,
                unit,
                category,
                source_ids[source]
            ):
                inserted += 1

    # NIH reference assertions
    nih_reference_groups = [
        get_iron_reference_values(),
        get_calcium_reference_values(),
        get_vitamin_c_reference_values()
    ]

    for reference_group in nih_reference_groups:
        for fact in reference_group:

            subject, predicate, object_value, value, unit, category, source = fact

            if insert_assertion(
                connection,
                subject,
                predicate,
                object_value,
                value,
                unit,
                category,
                source_ids[source]
            ):
                inserted += 1

    print("\nGuideline and DRI assertions inserted:", inserted)

    return inserted


# ============================================================
# MAIN SEEDING FUNCTION
# ============================================================

def seed_assertions():

    database = DatabaseManager()
    connection = database.get_connection()

    try:
        with connection:

            print("Starting assertion seeding...")

            food_count = seed_food_nutrient_assertions(connection)

            guideline_count = seed_guideline_assertions(connection)

            total = connection.execute(
                "SELECT COUNT(*) FROM assertions"
            ).fetchone()[0]

            sourced = connection.execute(
                """
                SELECT COUNT(*)
                FROM assertions
                WHERE source_id IS NOT NULL
                """
            ).fetchone()[0]

            source_count = connection.execute(
                "SELECT COUNT(*) FROM sources"
            ).fetchone()[0]

            print("\n========== ASSERTION SUMMARY ==========")
            print("New food assertions:", food_count)
            print("New guideline assertions:", guideline_count)
            print("Total assertions:", total)
            print("Sourced assertions:", sourced)
            print("Registered sources:", source_count)
            print("=======================================")

    finally:
        connection.close()


if __name__ == "__main__":
    seed_assertions()
