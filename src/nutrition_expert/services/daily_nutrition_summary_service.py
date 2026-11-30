
from datetime import date
import math

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.nutrition_calculator import (
    NutritionCalculator,
)


class DailyNutritionSummaryService:
    """Generates daily nutrition summaries for the authenticated user."""

    VALID_MEAL_TYPES = (
        "breakfast",
        "lunch",
        "dinner",
        "snack",
    )

    FOOD_GROUP_CLASSIFICATION = {
        # Whole grains
        "barley, whole grain flour": {"whole_grains"},
        "corn, whole grain flour": {"whole_grains"},
        "oats, regular and quick, dry": {"whole_grains"},
        "wheat flour, whole-grain": {"whole_grains"},
        "bread, whole-wheat": {"whole_grains"},

        # Fruits
        "apples, raw, with skin": {"fruits"},
        "bananas, raw": {"fruits"},
        "guavas, common, raw": {"fruits"},
        "mangoes, raw": {"fruits"},
        "oranges, raw": {"fruits"},
        "dates, deglet noor": {"fruits"},

        # Vegetables
        "broccoli, raw": {"vegetables"},
        "carrots, raw": {"vegetables"},
        "cucumber, with peel, raw": {"vegetables"},
        "hot pepper": {"vegetables"},
        "mint leaves": {"vegetables"},
        "moongra": {"vegetables"},
        "mushroom": {"vegetables"},
        "mustard leaves": {"vegetables"},
        "onions, raw": {"vegetables"},
        "pumpkin": {"vegetables"},
        "spinach, raw": {"vegetables"},
        "sweet pepper": {"vegetables"},
        "tinda": {"vegetables"},
        "tomatoes, red, ripe, raw": {"vegetables"},
        "beetroot": {"vegetables"},

        # Pulses and legumes
        "garden peas, cooked": {"pulses", "plant_protein"},
        "garden peas, raw": {"pulses", "plant_protein"},
        "mash bean, cooked": {"pulses", "plant_protein"},
        "mash bean, raw": {"pulses", "plant_protein"},
        "mung bean, cooked": {"pulses", "plant_protein"},
        "mung bean, raw": {"pulses", "plant_protein"},
        "pigeon pea, cooked": {"pulses", "plant_protein"},
        "pigeon pea, raw": {"pulses", "plant_protein"},
        "chickpeas, mature seeds, cooked, boiled": {
            "pulses",
            "plant_protein",
        },
        "lentils, mature seeds, cooked, boiled, without salt": {
            "pulses",
            "plant_protein",
        },

        # Nuts and seeds
        "almonds": {"nuts", "plant_protein"},
        "peanuts, all types, raw": {"nuts", "plant_protein"},
        "walnuts, english": {"nuts", "plant_protein"},

        # Dairy
        "milk, whole, 3.25% milkfat": {"dairy"},

        # Eggs
        "egg, whole, cooked, hard-boiled": {"eggs"},
    }

    KNOWN_EXCLUDED_FOODS = {
        "corn bread",
        "pasta, cooked, enriched",
        "rice, white, long-grain, regular, enriched, cooked",
        "potatoes, boiled, flesh without skin",
    }

    FOOD_GROUP_CATEGORY_CLASSIFICATION = {
        "dairy products": {"dairy"},
        "eggs": {"eggs"},
        "fruits": {"fruits"},
        "fruits and dry fruits": {"fruits"},
        "legumes": {"pulses", "plant_protein"},
        "nuts and seeds": {"nuts", "plant_protein"},
        "pulses and legumes": {"pulses", "plant_protein"},
        "vegetables": {"vegetables"},
    }

    KNOWN_EXCLUDED_CATEGORIES = {
        "meat and poultry",
        "seafood",
    }

    FOOD_GROUP_KEYS = (
        "whole_grains",
        "pulses",
        "fruits",
        "vegetables",
        "nuts",
        "dairy",
        "eggs",
        "plant_protein",
    )

    UNSUPPORTED_FOOD_GROUPS = {
        "unsaturated_fat_sources_g": (
            "The database does not yet contain sufficient "
            "food-source classification for this measurement."
        ),
        "minimally_processed_foods_g": (
            "Food processing classifications have not yet "
            "been established."
        ),
    }

    def __init__(self, database_manager=None, session_manager=None):
        if session_manager is None:
            raise ValueError(
                "A SessionManager is required to generate daily summaries."
            )

        self.database = database_manager or DatabaseManager()
        self.session_manager = session_manager
        self.calculator = NutritionCalculator()

    @staticmethod
    def _validate_user_id(user_id):
        if (
            isinstance(user_id, bool)
            or not isinstance(user_id, int)
            or user_id <= 0
        ):
            raise ValueError("User ID must be a positive integer.")

    @staticmethod
    def _validate_meal_date(meal_date):
        if not isinstance(meal_date, str):
            raise ValueError(
                "Meal date must be a YYYY-MM-DD string."
            )

        try:
            parsed_date = date.fromisoformat(meal_date)
        except ValueError:
            raise ValueError(
                "Invalid meal date. Use YYYY-MM-DD."
            )

        if parsed_date.isoformat() != meal_date:
            raise ValueError(
                "Meal date must use YYYY-MM-DD format."
            )

        return meal_date

    @staticmethod
    def _empty_nutrient_totals(nutrients):
        """Create unavailable nutrient totals for an empty log."""

        return {
            nutrient["name"]: {
                "unit": nutrient["unit"],
                "total": None,
                "partial_total": 0.0,
                "complete": False,
                "known_food_count": 0,
                "missing_food_count": 0,
            }
            for nutrient in nutrients
        }

    @staticmethod
    def _round_amount(value):
        return round(value, 4)

    @staticmethod
    def _get_meal_tracking_quality(connection, user_id, meal_date):
        """Inspect meal records independently of nutrient availability."""

        rows = connection.execute(
            """
            SELECT
                ml.meal_id,
                ml.food_id,
                ml.quantity_grams,
                ml.meal_type,
                f.food_id AS matched_food_id
            FROM meal_logs ml
            LEFT JOIN foods f
                ON f.food_id = ml.food_id
            WHERE ml.user_id = ?
              AND ml.meal_date = ?
            ORDER BY ml.meal_id
            """,
            (user_id, meal_date),
        ).fetchall()

        quantities_valid = True
        meal_types_valid = True
        food_records_valid = True

        duplicate_signatures = {}

        for row in rows:
            if row["matched_food_id"] is None:
                food_records_valid = False

            try:
                quantity = float(row["quantity_grams"])

                if not math.isfinite(quantity) or quantity <= 0:
                    quantities_valid = False

            except (TypeError, ValueError, OverflowError):
                quantities_valid = False
                quantity = None

            meal_type = row["meal_type"]

            if (
                not isinstance(meal_type, str)
                or meal_type not in DailyNutritionSummaryService.VALID_MEAL_TYPES
            ):
                meal_types_valid = False

            signature = (
                row["food_id"],
                quantity,
                meal_type,
            )

            duplicate_signatures[signature] = (
                duplicate_signatures.get(signature, 0) + 1
            )

        duplicate_entries_detected = any(
            count > 1
            for count in duplicate_signatures.values()
        )

        return {
            "has_entries": len(rows) > 0,
            "date_valid": True,
            "quantities_valid": quantities_valid,
            "meal_types_valid": meal_types_valid,
            "food_records_valid": food_records_valid,
            "duplicate_entries_detected": duplicate_entries_detected,
            "logged_entry_count": len(rows),
        }

    @classmethod
    def _build_food_group_summary(
        cls,
        food_items,
        logged_entry_count,
        quantities_valid,
        meal_types_valid,
        food_records_valid,
    ):
        """Calculate food-group quantities only when all entries are valid."""

        group_totals = {
            group: 0.0
            for group in cls.FOOD_GROUP_KEYS
        }

        group_food_counts = {
            group: 0
            for group in cls.FOOD_GROUP_KEYS
        }

        classification_complete = True
        classified_food_count = 0
        unclassified_foods = set()

        for food_item in food_items:
            food_name = food_item["food_name"].strip().casefold()
            category = str(food_item.get("category") or "").strip().casefold()

            groups = cls.FOOD_GROUP_CLASSIFICATION.get(food_name)

            is_known_excluded = (
                food_name in cls.KNOWN_EXCLUDED_FOODS
                or category in cls.KNOWN_EXCLUDED_CATEGORIES
            )

            if groups is None and not is_known_excluded:
                groups = cls.FOOD_GROUP_CATEGORY_CLASSIFICATION.get(category)

            if groups is None and not is_known_excluded:
                classification_complete = False
                unclassified_foods.add(food_item["food_name"].strip())
                continue

            classified_food_count += 1

            quantity = food_item["quantity_grams"]

            if (
                quantity is None
                or not math.isfinite(quantity)
                or quantity <= 0
            ):
                classification_complete = False
                continue

            if is_known_excluded:
                continue

            for group in groups:
                group_totals[group] += quantity
                group_food_counts[group] += 1

        all_entries_accounted_for = (
            len(food_items) == logged_entry_count
        )

        measurements_available = (
            logged_entry_count > 0
            and all_entries_accounted_for
            and quantities_valid
            and meal_types_valid
            and food_records_valid
            and classification_complete
        )

        result = {}

        for group in cls.FOOD_GROUP_KEYS:
            key = f"{group}_g"

            result[key] = {
                "total": (
                    cls._round_amount(group_totals[group])
                    if measurements_available
                    else None
                ),
                "unit": "g",
                "available": measurements_available,
                "food_count": group_food_counts[group],
            }

        fruits_vegetables_total = (
            group_totals["fruits"] + group_totals["vegetables"]
        )

        result["fruits_vegetables_g"] = {
            "total": (
                cls._round_amount(fruits_vegetables_total)
                if measurements_available
                else None
            ),
            "unit": "g",
            "available": measurements_available,
            "food_count": (
                group_food_counts["fruits"]
                + group_food_counts["vegetables"]
            ),
        }

        for key, reason in cls.UNSUPPORTED_FOOD_GROUPS.items():
            result[key] = {
                "total": None,
                "unit": "g",
                "available": False,
                "food_count": 0,
                "reason": reason,
            }

        return {
            "totals": result,
            "classification_complete": classification_complete,
            "measurements_available": measurements_available,
            "logged_entry_count": logged_entry_count,
            "classified_food_count": classified_food_count,
            "unclassified_foods": sorted(unclassified_foods, key=str.casefold),
        }

    def _calculate_calorie_progress(
        self,
        profile,
        energy_data,
        logged_entry_count,
    ):
        calculations = self.calculator.calculate_profile(
            age=profile["age"],
            sex=profile["sex"],
            weight_kg=profile["weight_kg"],
            height_cm=profile["height_cm"],
            activity_level=profile["activity_level"],
            goal=profile["goal"],
        )

        target = calculations["nutrition.daily_calorie_target"]
        target_status = calculations["nutrition.calorie_target_status"]

        if target is None:
            return {
                "status": target_status,
                "daily_target": None,
                "consumed": None,
                "remaining_or_over": None,
                "percentage_consumed": None,
                "message": calculations["nutrition.safety_message"],
            }

        if logged_entry_count == 0:
            return {
                "status": "no_meals_logged",
                "daily_target": target,
                "consumed": None,
                "remaining_or_over": None,
                "percentage_consumed": None,
                "message": "No meals have been logged for this date.",
            }

        if not energy_data["complete"]:
            return {
                "status": "incomplete_nutrient_data",
                "daily_target": target,
                "consumed": None,
                "remaining_or_over": None,
                "percentage_consumed": None,
                "message": (
                    "Calorie progress is unavailable because "
                    "one or more logged foods have missing "
                    "energy data or food records."
                ),
            }

        consumed = energy_data["total"]

        difference = round(target - consumed, 2)
        percentage = round((consumed / target) * 100, 2)

        if difference > 0:
            message = (
                "Calories remaining to reach the estimated "
                "daily target."
            )
        elif difference < 0:
            message = (
                "Logged calorie intake has exceeded the "
                "estimated daily target."
            )
        else:
            message = (
                "Logged calorie intake matches the "
                "estimated daily target."
            )

        return {
            "status": "calculated",
            "daily_target": target,
            "consumed": consumed,
            "remaining_or_over": difference,
            "percentage_consumed": percentage,
            "message": message,
        }

    def get_daily_summary(self, user_id, meal_date):
        """Generate a daily summary for the authenticated user."""

        self._validate_user_id(user_id)
        meal_date = self._validate_meal_date(meal_date)

        authorized_user_id = self.session_manager.authorize_user(
            user_id
        )

        connection = self.database.get_connection()

        try:
            user = connection.execute(
                """
                SELECT
                    user_id,
                    name,
                    age,
                    sex,
                    weight_kg,
                    height_cm,
                    activity_level,
                    goal
                FROM user_profiles
                WHERE user_id = ?
                """,
                (authorized_user_id,),
            ).fetchone()

            if user is None:
                raise ValueError("User profile does not exist.")

            profile = dict(user)

            # 1. Inspect meal-entry quality.
            meal_tracking_quality = self._get_meal_tracking_quality(
                connection,
                authorized_user_id,
                meal_date,
            )

            logged_entry_count = meal_tracking_quality[
                "logged_entry_count"
            ]

            # 2. Retrieve nutrient definitions.
            nutrient_rows = connection.execute(
                """
                SELECT nutrient_id, name, unit
                FROM nutrients
                ORDER BY nutrient_id
                """
            ).fetchall()

            nutrients = [
                {
                    "nutrient_id": row["nutrient_id"],
                    "name": row["name"],
                    "unit": row["unit"],
                }
                for row in nutrient_rows
            ]

            # 3. Retrieve logged foods and their nutrient records.
            meal_rows = connection.execute(
                """
                SELECT
                    ml.meal_id,
                    ml.food_id,
                    ml.quantity_grams,
                    ml.meal_type,
                    ml.meal_date,
                    f.name AS food_name,
                    f.category AS food_category,
                    fn.nutrient_id,
                    fn.amount AS nutrient_amount,
                    fn.basis_grams,
                    n.name AS nutrient_name,
                    n.unit AS nutrient_unit

                FROM meal_logs ml

                JOIN foods f
                    ON f.food_id = ml.food_id

                LEFT JOIN food_nutrients fn
                    ON fn.food_id = ml.food_id

                LEFT JOIN nutrients n
                    ON n.nutrient_id = fn.nutrient_id

                WHERE ml.user_id = ?
                  AND ml.meal_date = ?

                ORDER BY
                    CASE ml.meal_type
                        WHEN 'breakfast' THEN 1
                        WHEN 'lunch' THEN 2
                        WHEN 'dinner' THEN 3
                        WHEN 'snack' THEN 4
                        ELSE 5
                    END,
                    ml.meal_id
                """,
                (authorized_user_id, meal_date),
            ).fetchall()

            daily_totals = self._empty_nutrient_totals(nutrients)

            meal_summaries = {
                meal_type: {
                    "food_count": 0,
                    "foods": [],
                    "nutrients": self._empty_nutrient_totals(
                        nutrients
                    ),
                }
                for meal_type in self.VALID_MEAL_TYPES
            }

            food_lookup = {}

            # 4. Build individual food entries.
            for row in meal_rows:
                meal_id = row["meal_id"]

                if meal_id in food_lookup:
                    continue

                try:
                    quantity = float(row["quantity_grams"])
                except (TypeError, ValueError, OverflowError):
                    quantity = None

                meal_type = row["meal_type"]

                food_item = {
                    "meal_id": meal_id,
                    "food_id": row["food_id"],
                    "food_name": row["food_name"],
                    "category": row["food_category"],
                    "quantity_grams": quantity,
                    "meal_type": meal_type,
                    "nutrients": {},
                }

                food_lookup[meal_id] = food_item

                if meal_type in self.VALID_MEAL_TYPES:
                    meal_summaries[meal_type]["foods"].append(
                        food_item
                    )

                    meal_summaries[meal_type]["food_count"] += 1

            # 5. Calculate nutrient totals.
            for row in meal_rows:
                if row["nutrient_id"] is None:
                    continue

                meal_id = row["meal_id"]
                nutrient_name = row["nutrient_name"]

                if meal_id not in food_lookup:
                    continue

                quantity = food_lookup[meal_id]["quantity_grams"]

                if quantity is None:
                    continue

                if not math.isfinite(quantity) or quantity <= 0:
                    continue

                amount = float(row["nutrient_amount"])
                basis_grams = float(row["basis_grams"])

                if (
                    not math.isfinite(amount)
                    or not math.isfinite(basis_grams)
                    or basis_grams <= 0
                ):
                    raise ValueError(
                        "Invalid nutrient data found in the database."
                    )

                calculated_amount = (
                    amount * quantity / basis_grams
                )

                food_item = food_lookup[meal_id]

                food_item["nutrients"][nutrient_name] = {
                    "amount": self._round_amount(calculated_amount),
                    "unit": row["nutrient_unit"],
                }

                daily_nutrient = daily_totals[nutrient_name]

                daily_nutrient["partial_total"] += calculated_amount
                daily_nutrient["known_food_count"] += 1

                meal_type = food_item["meal_type"]

                if meal_type in self.VALID_MEAL_TYPES:
                    meal_nutrient = meal_summaries[
                        meal_type
                    ]["nutrients"][nutrient_name]

                    meal_nutrient["partial_total"] += calculated_amount
                    meal_nutrient["known_food_count"] += 1

            total_food_count = len(food_lookup)

            # 6. Finalize daily nutrient totals.
            # Use actual logged entries as the denominator so missing
            # food records cannot silently produce complete totals.
            for nutrient_data in daily_totals.values():
                missing_count = (
                    logged_entry_count
                    - nutrient_data["known_food_count"]
                )

                nutrient_data["missing_food_count"] = max(
                    0, missing_count
                )

                nutrient_data["complete"] = (
                    logged_entry_count > 0
                    and missing_count == 0
                )

                nutrient_data["partial_total"] = (
                    self._round_amount(
                        nutrient_data["partial_total"]
                    )
                )

                nutrient_data["total"] = (
                    nutrient_data["partial_total"]
                    if nutrient_data["complete"]
                    else None
                )

            # 7. Finalize each meal's nutrient totals.
            for meal_data in meal_summaries.values():
                meal_food_count = meal_data["food_count"]

                for nutrient_data in meal_data["nutrients"].values():
                    missing_count = (
                        meal_food_count
                        - nutrient_data["known_food_count"]
                    )

                    nutrient_data["missing_food_count"] = max(
                        0, missing_count
                    )

                    nutrient_data["complete"] = (
                        meal_food_count > 0
                        and missing_count == 0
                    )

                    nutrient_data["partial_total"] = (
                        self._round_amount(
                            nutrient_data["partial_total"]
                        )
                    )

                    nutrient_data["total"] = (
                        nutrient_data["partial_total"]
                        if nutrient_data["complete"]
                        else None
                    )

            # 8. Calculate food-group quantities.
            food_group_summary = self._build_food_group_summary(
                food_items=list(food_lookup.values()),
                logged_entry_count=logged_entry_count,
                quantities_valid=meal_tracking_quality[
                    "quantities_valid"
                ],
                meal_types_valid=meal_tracking_quality[
                    "meal_types_valid"
                ],
                food_records_valid=meal_tracking_quality[
                    "food_records_valid"
                ],
            )

            # 9. Calculate calorie progress.
            energy_data = daily_totals.get(
                "Energy",
                {
                    "total": None,
                    "complete": False,
                },
            )

            calorie_progress = self._calculate_calorie_progress(
                profile,
                energy_data,
                logged_entry_count,
            )

            # 10. Return the complete summary.
            return {
                "user_id": authorized_user_id,
                "user_name": profile["name"],
                "meal_date": meal_date,
                "food_count": total_food_count,
                "daily_calorie_progress": calorie_progress,
                "daily_totals": daily_totals,
                "meal_breakdown": meal_summaries,
                "food_group_totals": food_group_summary["totals"],
                "food_group_quality": {
                    "classification_complete": (
                        food_group_summary["classification_complete"]
                    ),
                    "measurements_available": (
                        food_group_summary["measurements_available"]
                    ),
                    "logged_entry_count": (
                        food_group_summary["logged_entry_count"]
                    ),
                    "classified_food_count": (
                        food_group_summary["classified_food_count"]
                    ),
                    "unclassified_foods": (
                        food_group_summary["unclassified_foods"]
                    ),
                    "quantities_valid": meal_tracking_quality[
                        "quantities_valid"
                    ],
                    "meal_types_valid": meal_tracking_quality[
                        "meal_types_valid"
                    ],
                    "food_records_valid": meal_tracking_quality[
                        "food_records_valid"
                    ],
                },
                "meal_tracking_quality": meal_tracking_quality,
                "data_quality": {
                    "nutrient_count": len(nutrients),
                    "logged_food_count": total_food_count,
                    "has_logged_foods": logged_entry_count > 0,
                    "logged_entry_count": logged_entry_count,
                    "quantities_valid": (
                        meal_tracking_quality["quantities_valid"]
                    ),
                    "meal_types_valid": (
                        meal_tracking_quality["meal_types_valid"]
                    ),
                    "food_records_valid": (
                        meal_tracking_quality["food_records_valid"]
                    ),
                    "duplicate_entries_detected": (
                        meal_tracking_quality[
                            "duplicate_entries_detected"
                        ]
                    ),
                    "food_group_classification_complete": (
                        food_group_summary["classification_complete"]
                    ),
                    "food_group_measurements_available": (
                        food_group_summary["measurements_available"]
                    ),
                },
            }

        finally:
            connection.close()
