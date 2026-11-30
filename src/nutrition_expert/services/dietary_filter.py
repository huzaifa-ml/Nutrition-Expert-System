
from src.nutrition_expert.database.db_manager import DatabaseManager


class DietaryFilter:
    """Apply dietary, halal, and evidence-backed allergen eligibility rules."""

    VALID_DIETARY_TYPES = {"vegetarian", "non_vegetarian"}

    def __init__(self, database_manager=None):
        self.database = database_manager or DatabaseManager()

    def get_allergy_catalog(self):
        connection = self.database.get_connection()
        try:
            rows = connection.execute(
                """
                SELECT allergy_id, allergen_name, category
                FROM allergies
                ORDER BY allergen_name
                """
            ).fetchall()

            return [dict(row) for row in rows]
        finally:
            connection.close()

    def filter_foods_by_allergies(self, allergen_names, dietary_type=None):
        """
        A candidate must satisfy every applicable safety condition:
        - active food and selected dietary preference;
        - evidence-backed verified halal assessment;
        - evidence-backed free_from assessment for every selected allergy.

        Missing assessments are unknown, not safe.
        Legacy food_allergens records count as positive contains evidence.
        """

        if not isinstance(allergen_names, (list, tuple, set)):
            raise ValueError("Allergen names must be provided as a list.")

        if not all(isinstance(name, str) for name in allergen_names):
            raise ValueError("Every allergen name must be a string.")

        normalized_names = {
            name.strip().casefold()
            for name in allergen_names
            if name.strip()
        }

        if dietary_type is not None:
            if not isinstance(dietary_type, str):
                raise ValueError("Dietary type must be a string.")

            dietary_type = dietary_type.strip().casefold()

            if dietary_type not in self.VALID_DIETARY_TYPES:
                raise ValueError(f"Invalid dietary type: {dietary_type}")

        connection = self.database.get_connection()

        try:
            catalog_rows = connection.execute(
                """
                SELECT allergy_id, allergen_name, category
                FROM allergies
                """
            ).fetchall()

            catalog_lookup = {
                row["allergen_name"].casefold(): row
                for row in catalog_rows
            }

            unknown = normalized_names - set(catalog_lookup)

            if unknown:
                raise ValueError(
                    "Unknown allergens: " + ", ".join(sorted(unknown))
                )

            foods = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT food_id, name, category, preparation, dietary_type
                    FROM foods
                    WHERE is_active = 1
                    ORDER BY name
                    """
                ).fetchall()
            ]

            total_active_foods = len(foods)
            food_by_id = {food["food_id"]: food for food in foods}

            if dietary_type == "vegetarian":
                dietary_eligible = [
                    food for food in foods
                    if food["dietary_type"] == "vegetarian"
                ]

            elif dietary_type == "non_vegetarian":
                dietary_eligible = [
                    food for food in foods
                    if food["dietary_type"]
                    in {"vegetarian", "non_vegetarian"}
                ]

            else:
                dietary_eligible = foods.copy()

            dietary_ids = {
                food["food_id"] for food in dietary_eligible
            }

            # Halal eligibility requires evidence-backed verification.
            halal_rows = connection.execute(
                """
                SELECT food_id, status, source_id, reviewed_at
                FROM food_halal_assessments
                """
            ).fetchall()

            halal_status_by_food = {
                row["food_id"]: row
                for row in halal_rows
            }

            halal_ids = {
                food_id
                for food_id, row in halal_status_by_food.items()
                if (
                    row["status"] == "verified_halal"
                    and row["source_id"] is not None
                    and row["reviewed_at"]
                )
            }

            halal_not_eligible_ids = {
                food_id
                for food_id, row in halal_status_by_food.items()
                if row["status"] == "not_halal"
            }

            halal_eligible = [
                food for food in foods
                if food["food_id"] in halal_ids
            ]

            halal_not_eligible = [
                food for food in foods
                if food["food_id"] in halal_not_eligible_ids
            ]

            halal_unknown = [
                food for food in foods
                if (
                    food["food_id"] not in halal_ids
                    and food["food_id"] not in halal_not_eligible_ids
                )
            ]

            # Allergen eligibility.
            excluded_by_allergy = {}
            allergen_safe_ids = {
                food["food_id"] for food in foods
            }

            allergen_matches_by_food = {}
            allergen_unknown_by_name = {}
            allergen_coverage = []
            coverage_warnings = []

            for allergen_name in sorted(normalized_names):
                allergy = catalog_lookup[allergen_name]
                allergy_id = allergy["allergy_id"]

                assessments = connection.execute(
                    """
                    SELECT food_id, status, source_id, reviewed_at
                    FROM food_allergen_assessments
                    WHERE allergy_id = ?
                    """,
                    (allergy_id,),
                ).fetchall()

                status_by_food = {
                    row["food_id"]: row
                    for row in assessments
                }

                legacy_present = {
                    row[0]
                    for row in connection.execute(
                        """
                        SELECT food_id
                        FROM food_allergens
                        WHERE allergy_id = ?
                        """,
                        (allergy_id,),
                    ).fetchall()
                }

                present_ids = set(legacy_present)
                free_from_ids = set()

                for food_id, assessment in status_by_food.items():
                    if assessment["status"] == "contains":
                        present_ids.add(food_id)

                    elif (
                        assessment["status"] == "free_from"
                        and assessment["source_id"] is not None
                        and assessment["reviewed_at"]
                    ):
                        free_from_ids.add(food_id)

                excluded_by_allergy[allergen_name] = present_ids

                for food_id in present_ids:
                    allergen_matches_by_food.setdefault(
                        food_id, []
                    ).append(allergy["allergen_name"])

                unknown_ids = (
                    {food["food_id"] for food in foods}
                    - present_ids
                    - free_from_ids
                )

                allergen_unknown_by_name[allergen_name] = unknown_ids

                verified_count = len(present_ids | free_from_ids)

                allergen_coverage.append({
                    "allergen_name": allergy["allergen_name"],
                    "mapped_food_count": len(present_ids),
                    "verified_free_from_count": len(free_from_ids),
                    "unknown_food_count": len(unknown_ids),
                    "total_active_foods": total_active_foods,
                    "mapping_status": (
                        "complete"
                        if verified_count >= total_active_foods
                        else "incomplete"
                    ),
                })

                if unknown_ids:
                    coverage_warnings.append(
                        f"Allergen status for {allergy['allergen_name']} "
                        f"is unknown for {len(unknown_ids)} active food(s). "
                        "Those foods are excluded."
                    )

                # Every selected allergen must have verified free-from
                # evidence, and legacy contains records override it.
                allergen_safe_ids &= (
                    free_from_ids - legacy_present
                )

            excluded_ids = (
                set().union(*excluded_by_allergy.values())
                if excluded_by_allergy
                else set()
            )

            excluded_foods = []

            for food_id in sorted(excluded_ids):
                food = food_by_id.get(food_id)

                if food is None:
                    continue

                excluded_food = food.copy()

                # Retain the string field expected by existing consumers.
                excluded_food["matched_allergens"] = ", ".join(
                    sorted(set(allergen_matches_by_food.get(food_id, [])))
                )

                excluded_foods.append(excluded_food)

            unmatched_foods = [
                food
                for food in foods
                if (
                    normalized_names
                    and food["food_id"] not in excluded_ids
                    and food["food_id"] not in allergen_safe_ids
                )
            ]

            halal_warnings = []

            if halal_not_eligible:
                halal_warnings.append(
                    f"{len(halal_not_eligible)} active food(s) are "
                    "explicitly classified as not halal and are excluded."
                )

            if halal_unknown:
                halal_warnings.append(
                    f"Halal status is unknown for {len(halal_unknown)} "
                    "active food(s). They are excluded from recommendations."
                )

            combined_ids = dietary_ids & halal_ids & allergen_safe_ids

            combined_candidate_foods = [
                food
                for food in foods
                if food["food_id"] in combined_ids
            ]

            dietary_excluded = [
                food
                for food in foods
                if food["food_id"] not in dietary_ids
            ]

            unmatched_warning = None

            if unmatched_foods:
                unmatched_warning = (
                    "Foods without verified allergen-free assessments "
                    "are excluded. Missing allergen mappings do not "
                    "mean allergen-free."
                )

            return {
                "selected_allergens": sorted(normalized_names),
                "selected_dietary_type": dietary_type,
                "unmatched_foods": unmatched_foods,
                "excluded_foods": excluded_foods,
                "dietary_eligible_foods": dietary_eligible,
                "dietary_excluded_foods": dietary_excluded,
                "halal_eligible_foods": halal_eligible,
                "halal_unverified_foods": halal_unknown,
                "halal_excluded_foods": halal_not_eligible,
                "combined_candidate_foods": combined_candidate_foods,
                "unmatched_food_count": len(unmatched_foods),
                "excluded_food_count": len(excluded_foods),
                "dietary_eligible_count": len(dietary_eligible),
                "dietary_excluded_count": len(dietary_excluded),
                "halal_eligible_count": len(halal_eligible),
                "halal_unverified_count": len(halal_unknown),
                "combined_candidate_count": len(combined_candidate_foods),
                "total_active_foods": total_active_foods,
                "allergen_coverage": allergen_coverage,
                "coverage_warnings": coverage_warnings,
                "halal_warnings": halal_warnings,
                "unmatched_foods_warning": unmatched_warning,
            }

        finally:
            connection.close()
