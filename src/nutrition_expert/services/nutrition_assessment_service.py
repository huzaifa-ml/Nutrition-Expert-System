
from datetime import date

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.engine.inference_engine import InferenceEngine
from src.nutrition_expert.services.allergy_service import AllergyService
from src.nutrition_expert.services.daily_nutrition_summary_service import (
    DailyNutritionSummaryService,
)
from src.nutrition_expert.services.dietary_filter import DietaryFilter
from src.nutrition_expert.services.dietary_preference_service import (
    DietaryPreferenceService,
)
from src.nutrition_expert.services.nutrition_calculator import (
    NutritionCalculator,
)
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)


class NutritionAssessmentService:
    """Coordinate nutrition calculations, filtering and expert inference."""

    NUTRIENT_FACT_MAPPING = {
        "Energy": "energy",
        "Protein": "protein",
        "Carbohydrates": "carbohydrates",
        "Total Fat": "total_fat",
        "Dietary Fiber": "fiber",
        "Total Sugars": "total_sugars",
        "Saturated Fat": "saturated_fat",
        "Sodium": "sodium",
        "Calcium": "calcium",
        "Iron": "iron",
        "Potassium": "potassium",
        "Vitamin C": "vitamin_c",
    }

    NUTRIENT_FACT_ALIASES = {
        "energy": ("energy_kcal",),
        "protein": ("protein_g",),
        "carbohydrates": ("carbohydrates_g",),
        "total_fat": ("total_fat_g",),
        "fiber": ("fiber_g",),
        "total_sugars": ("total_sugars_g",),
        "saturated_fat": ("saturated_fat_g",),
        "sodium": ("sodium_mg",),
        "calcium": ("calcium_mg",),
        "iron": ("iron_mg",),
        "potassium": ("potassium_mg",),
        "vitamin_c": ("vitamin_c_mg",),
    }

    FOOD_GROUP_FACT_KEYS = (
        "whole_grains_g",
        "pulses_g",
        "fruits_g",
        "vegetables_g",
        "nuts_g",
        "dairy_g",
        "eggs_g",
        "plant_protein_g",
        "unsaturated_fat_sources_g",
        "minimally_processed_foods_g",
        "fruits_vegetables_g",
    )

    def __init__(self, database_manager=None, session_manager=None):
        if session_manager is None:
            raise ValueError(
                "A SessionManager is required to generate assessments."
            )

        self.database = database_manager or DatabaseManager()
        self.session_manager = session_manager

        self.profile_service = UserProfileService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.allergy_service = AllergyService(
            self.database,
            self.session_manager,
        )

        self.dietary_preference_service = DietaryPreferenceService(
            self.database,
            self.session_manager,
        )

        self.daily_summary_service = DailyNutritionSummaryService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.dietary_filter = DietaryFilter(self.database)
        self.calculator = NutritionCalculator()
        self.inference_engine = InferenceEngine(self.database)

    @staticmethod
    def _build_food_group_facts(daily_summary):
        """Build food-group facts without treating unavailable values as zero."""

        facts = {}

        food_group_totals = daily_summary.get(
            "food_group_totals",
            {},
        )

        for fact_key in NutritionAssessmentService.FOOD_GROUP_FACT_KEYS:
            measurement = food_group_totals.get(fact_key)

            available = (
                isinstance(measurement, dict)
                and measurement.get("available") is True
                and measurement.get("total") is not None
            )

            facts[f"intake.{fact_key}_available"] = available

            if available:
                facts[f"intake.{fact_key}"] = float(
                    measurement["total"]
                )

        return facts

    @staticmethod
    def _build_intake_facts(daily_summary):
        """Build inference facts from measured daily intake."""

        facts = {}

        daily_totals = daily_summary["daily_totals"]

        tracking_quality = daily_summary.get(
            "meal_tracking_quality",
            {},
        )

        # Prefer the actual meal-log existence check.
        # Fall back to food_count for older summary structures.
        has_logged_foods = tracking_quality.get(
            "has_entries",
            daily_summary["food_count"] > 0,
        ) is True

        facts["meal_tracking.has_entries"] = has_logged_foods

        # The summary service validates the supplied date before returning.
        facts["meal_tracking.date_valid"] = True

        complete_values = {}

        for nutrient_name, fact_key in (
            NutritionAssessmentService.NUTRIENT_FACT_MAPPING.items()
        ):
            nutrient_data = daily_totals.get(nutrient_name)

            is_complete = (
                has_logged_foods
                and nutrient_data is not None
                and nutrient_data["complete"] is True
                and nutrient_data["total"] is not None
            )

            facts[
                f"intake.data_quality.{fact_key}_complete"
            ] = is_complete

            if not is_complete:
                continue

            value = float(nutrient_data["total"])
            complete_values[fact_key] = value

            facts[f"intake.{fact_key}"] = value

            for alias in (
                NutritionAssessmentService.NUTRIENT_FACT_ALIASES.get(
                    fact_key,
                    (),
                )
            ):
                facts[f"intake.{alias}"] = value

        # Explicit aliases used by WHO and DRI rules.
        if "fiber" in complete_values:
            facts["intake.fiber_g"] = complete_values["fiber"]

        if "sodium" in complete_values:
            facts["intake.sodium_mg"] = complete_values["sodium"]

        if "potassium" in complete_values:
            facts["intake.potassium_mg"] = complete_values["potassium"]

        # Calculate energy percentages only from complete measurements.
        energy = complete_values.get("energy")

        if energy is not None and energy > 0:
            percentage_factors = {
                "carbohydrates": (
                    "intake.carbohydrate_energy_pct",
                    4.0,
                ),
                "protein": (
                    "intake.protein_energy_pct",
                    4.0,
                ),
                "total_fat": (
                    "intake.total_fat_energy_pct",
                    9.0,
                ),
                "saturated_fat": (
                    "intake.saturated_fat_energy_pct",
                    9.0,
                ),
            }

            for nutrient_key, (fact_name, factor) in (
                percentage_factors.items()
            ):
                nutrient_amount = complete_values.get(nutrient_key)

                if nutrient_amount is not None:
                    percentage = (
                        nutrient_amount * factor / energy
                    ) * 100

                    facts[fact_name] = round(percentage, 4)

        facts["meal_tracking.energy_total_complete"] = facts[
            "intake.data_quality.energy_complete"
        ]

        # Transfer food-group measurements and availability.
        facts.update(
            NutritionAssessmentService._build_food_group_facts(
                daily_summary
            )
        )

        # Transfer only quality facts actually measured by the summary.
        quality_fact_mapping = {
            "has_entries": "has_entries",
            "date_valid": "date_valid",
            "quantities_valid": "quantities_valid",
            "meal_types_valid": "meal_types_valid",
            "food_records_valid": "food_records_valid",
            "duplicate_entries_detected": (
                "duplicate_entries_detected"
            ),
        }

        for source_key, fact_key in quality_fact_mapping.items():
            if source_key in tracking_quality:
                facts[f"meal_tracking.{fact_key}"] = (
                    tracking_quality[source_key]
                )

        return facts

    @staticmethod
    def _build_food_filter_facts(
        food_filter,
        allergen_names,
        dietary_type,
    ):
        """Convert successfully executed filter results into facts."""

        facts = {}

        combined_count = food_filter["combined_candidate_count"]

        facts["food_filter.has_eligible_foods"] = (
            combined_count > 0
        )

        # The allergy filter runs even when no allergies are recorded.
        facts["food_filter.allergy_filter_applied"] = True

        facts["food_filter.dietary_filter_applied"] = (
            dietary_type is not None
        )

        facts["food_filter.allergen_matches_excluded"] = (
            food_filter["excluded_food_count"] > 0
        )

        facts["food_filter.halal_verification_applied"] = True

        facts["food_filter.no_verified_halal_foods"] = (
            food_filter["halal_eligible_count"] == 0
        )

        # Ranking is not performed by DietaryFilter.
        # Do not assert ranking availability without actual ranking.

        return facts

    @staticmethod
    def _collect_safety_messages(
        calculations,
        food_filter,
        inference_result,
    ):
        """Collect calculator warnings and inference safety messages."""

        safety_messages = []

        if calculations["nutrition.safety_message"]:
            safety_messages.append({
                "source": "nutrition_calculator",
                "message": calculations["nutrition.safety_message"],
            })

        for warning in food_filter["halal_warnings"]:
            safety_messages.append({
                "source": "halal_data_coverage",
                "message": warning,
            })

        for warning in food_filter["coverage_warnings"]:
            safety_messages.append({
                "source": "allergen_data_coverage",
                "message": warning,
            })

        if food_filter["unmatched_foods_warning"]:
            safety_messages.append({
                "source": "allergen_data_coverage",
                "message": food_filter["unmatched_foods_warning"],
            })

        for alert in inference_result["alerts"]:
            safety_messages.append({
                "source": "inference_engine",
                "rule_id": alert["rule_id"],
                "message": alert["message"],
                "explanation": alert["explanation"],
            })

        for referral in inference_result["referrals"]:
            safety_messages.append({
                "source": "inference_engine",
                "rule_id": referral["rule_id"],
                "message": referral["message"],
                "explanation": referral["explanation"],
            })

        return safety_messages

    def generate_assessment(self, user_id, meal_date=None):
        """Generate an assessment for the authenticated user."""

        # 1. Verify ownership.
        authorized_user_id = self.session_manager.authorize_user(
            user_id
        )

        # 2. Retrieve the user's profile.
        profile = self.profile_service.get_profile(
            authorized_user_id
        )

        if profile is None:
            raise ValueError(
                f"User profile with ID {authorized_user_id} does not exist."
            )

        # 3. Calculate nutrition requirements.
        calculations = self.calculator.calculate_profile(
            age=profile["age"],
            sex=profile["sex"],
            weight_kg=profile["weight_kg"],
            height_cm=profile["height_cm"],
            activity_level=profile["activity_level"],
            goal=profile["goal"],
        )

        # 4. Retrieve allergies.
        allergies = self.allergy_service.get_user_allergies(
            authorized_user_id
        )

        allergen_names = [
            allergy["allergen_name"]
            for allergy in allergies
        ]

        # 5. Retrieve dietary preferences.
        dietary_preferences = (
            self.dietary_preference_service.get_user_preferences(
                authorized_user_id
            )
        )

        dietary_types = [
            preference["preference_value"]
            for preference in dietary_preferences
            if preference["preference_type"] == "diet_type"
        ]

        if len(dietary_types) > 1:
            raise ValueError(
                "User has conflicting dietary preferences. "
                "Only one dietary type can be active."
            )

        dietary_type = (
            dietary_types[0]
            if dietary_types
            else None
        )

        # 6. Apply dietary, halal and allergy filtering.
        food_filter = self.dietary_filter.filter_foods_by_allergies(
            allergen_names=allergen_names,
            dietary_type=dietary_type,
        )

        # 7. Generate daily intake summary.
        if meal_date is None:
            meal_date = date.today().isoformat()

        daily_summary = self.daily_summary_service.get_daily_summary(
            authorized_user_id,
            meal_date,
        )

        # 8. Combine calculated and measured facts.
        inference_facts = dict(calculations)

        inference_facts.update(
            self._build_intake_facts(daily_summary)
        )

        inference_facts.update(
            self._build_food_filter_facts(
                food_filter,
                allergen_names,
                dietary_type,
            )
        )

        # Assert completeness only after successful service execution.
        inference_facts["assessment.profile_data_complete"] = True
        inference_facts["assessment.food_filter_complete"] = True

        inference_facts["profile.dietary_preference_set"] = (
            dietary_type is not None
        )

        if dietary_type is not None:
            inference_facts["profile.dietary_type"] = dietary_type

        # 9. Run inference.
        inference_result = self.inference_engine.run(
            inference_facts
        )

        # 10. Collect safety messages.
        safety_messages = self._collect_safety_messages(
            calculations,
            food_filter,
            inference_result,
        )

        # 11. Return assessment.
        return {
            "user_id": authorized_user_id,
            "profile": profile,
            "calculations": calculations,
            "daily_summary": daily_summary,
            "allergies": allergies,
            "dietary_preferences": dietary_preferences,
            "food_filter": food_filter,
            "inference": inference_result,
            "safety_messages": safety_messages,
        }
