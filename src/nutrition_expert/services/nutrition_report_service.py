
from datetime import date, timedelta

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.daily_nutrition_summary_service import (
    DailyNutritionSummaryService,
)


class NutritionReportService:
    """Generates authenticated-user nutrition reports over date ranges."""

    MAX_REPORT_DAYS = 366

    def __init__(self, database_manager=None, session_manager=None):
        if session_manager is None:
            raise ValueError(
                "A SessionManager is required to generate nutrition reports."
            )

        self.database = database_manager or DatabaseManager()
        self.session_manager = session_manager

        self.daily_summary_service = DailyNutritionSummaryService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

    @staticmethod
    def _validate_user_id(user_id):
        DailyNutritionSummaryService._validate_user_id(user_id)

    @staticmethod
    def _validate_date(value, field_name):
        if not isinstance(value, str):
            raise ValueError(
                f"{field_name} must be a YYYY-MM-DD string."
            )

        try:
            parsed_date = date.fromisoformat(value)
        except ValueError:
            raise ValueError(
                f"Invalid {field_name}. Use YYYY-MM-DD format."
            )

        if parsed_date.isoformat() != value:
            raise ValueError(
                f"{field_name} must use YYYY-MM-DD format."
            )

        return parsed_date

    @classmethod
    def _get_date_range(cls, start_date, end_date):
        start = cls._validate_date(start_date, "Start date")
        end = cls._validate_date(end_date, "End date")

        if start > end:
            raise ValueError(
                "Start date cannot be later than end date."
            )

        number_of_days = (end - start).days + 1

        if number_of_days > cls.MAX_REPORT_DAYS:
            raise ValueError(
                f"Report range cannot exceed "
                f"{cls.MAX_REPORT_DAYS} days."
            )

        return [
            (start + timedelta(days=offset)).isoformat()
            for offset in range(number_of_days)
        ]

    @staticmethod
    def _get_logged_entry_count(summary):
        return summary["meal_tracking_quality"][
            "logged_entry_count"
        ]

    @staticmethod
    def _build_calorie_trend(summaries):
        trend = []

        for summary in summaries:
            progress = summary["daily_calorie_progress"]

            trend.append({
                "date": summary["meal_date"],
                "status": progress["status"],
                "daily_target": progress["daily_target"],
                "consumed": progress["consumed"],
                "remaining_or_over": progress[
                    "remaining_or_over"
                ],
                "percentage_consumed": progress[
                    "percentage_consumed"
                ],
            })

        return trend

    @staticmethod
    def _build_nutrient_trends(summaries):
        nutrient_names = []

        for summary in summaries:
            for nutrient_name in summary["daily_totals"]:
                if nutrient_name not in nutrient_names:
                    nutrient_names.append(nutrient_name)

        trends = {}

        for nutrient_name in nutrient_names:
            daily_values = []
            partial_total = 0.0
            logged_days = 0
            complete_logged_days = 0
            known_food_count = 0
            missing_food_count = 0
            unit = None

            for summary in summaries:
                nutrient = summary["daily_totals"].get(
                    nutrient_name
                )

                if nutrient is None:
                    continue

                unit = nutrient["unit"]

                logged_entry_count = (
                    NutritionReportService._get_logged_entry_count(
                        summary
                    )
                )

                has_logged_foods = logged_entry_count > 0

                if has_logged_foods:
                    logged_days += 1
                    partial_total += nutrient["partial_total"]
                    known_food_count += nutrient[
                        "known_food_count"
                    ]
                    missing_food_count += nutrient[
                        "missing_food_count"
                    ]

                    if nutrient["complete"]:
                        complete_logged_days += 1

                daily_values.append({
                    "date": summary["meal_date"],
                    "total": nutrient["total"],
                    "partial_total": nutrient["partial_total"],
                    "complete": nutrient["complete"],
                    "known_food_count": nutrient[
                        "known_food_count"
                    ],
                    "missing_food_count": nutrient[
                        "missing_food_count"
                    ],
                    "has_logged_foods": has_logged_foods,
                })

            aggregate_complete = (
                logged_days > 0
                and complete_logged_days == logged_days
            )

            trends[nutrient_name] = {
                "unit": unit,
                "daily_values": daily_values,
                "total": (
                    round(partial_total, 4)
                    if aggregate_complete
                    else None
                ),
                "partial_total": round(partial_total, 4),
                "complete": aggregate_complete,
                "logged_days": logged_days,
                "complete_logged_days": complete_logged_days,
                "known_food_count": known_food_count,
                "missing_food_count": missing_food_count,
            }

        return trends

    @staticmethod
    def _build_meal_distribution(summaries):
        meal_types = (
            "breakfast",
            "lunch",
            "dinner",
            "snack",
        )

        result = {}

        for meal_type in meal_types:
            total_food_count = 0
            logged_days = 0
            complete_energy_days = 0
            partial_energy_total = 0.0

            daily_values = []

            for summary in summaries:
                meal_data = summary["meal_breakdown"][
                    meal_type
                ]

                food_count = meal_data["food_count"]
                energy = meal_data["nutrients"].get("Energy")

                if energy is None:
                    continue

                has_entries = food_count > 0

                if has_entries:
                    logged_days += 1
                    total_food_count += food_count
                    partial_energy_total += energy[
                        "partial_total"
                    ]

                    if energy["complete"]:
                        complete_energy_days += 1

                daily_values.append({
                    "date": summary["meal_date"],
                    "food_count": food_count,
                    "energy": energy["total"],
                    "partial_energy": energy["partial_total"],
                    "energy_complete": energy["complete"],
                })

            energy_complete = (
                logged_days > 0
                and complete_energy_days == logged_days
            )

            result[meal_type] = {
                "food_count": total_food_count,
                "logged_days": logged_days,
                "energy_total": (
                    round(partial_energy_total, 4)
                    if energy_complete
                    else None
                ),
                "partial_energy_total": round(
                    partial_energy_total,
                    4,
                ),
                "energy_complete": energy_complete,
                "daily_values": daily_values,
            }

        return result

    @staticmethod
    def _build_food_group_trends(summaries):
        group_names = (
            "whole_grains",
            "pulses",
            "fruits",
            "vegetables",
            "nuts",
            "dairy",
            "eggs",
            "plant_protein",
            "fruits_vegetables",
        )

        result = {}

        for group_name in group_names:
            key = f"{group_name}_g"

            daily_values = []
            partial_total = 0.0
            logged_days = 0
            complete_logged_days = 0

            for summary in summaries:
                group_data = summary["food_group_totals"].get(
                    key
                )

                if group_data is None:
                    continue

                logged_entry_count = (
                    NutritionReportService._get_logged_entry_count(
                        summary
                    )
                )

                has_logged_foods = logged_entry_count > 0

                if has_logged_foods:
                    logged_days += 1

                    if group_data["available"]:
                        partial_total += group_data["total"]
                        complete_logged_days += 1

                daily_values.append({
                    "date": summary["meal_date"],
                    "total": group_data["total"],
                    "available": group_data["available"],
                    "food_count": group_data["food_count"],
                    "has_logged_foods": has_logged_foods,
                })

            aggregate_complete = (
                logged_days > 0
                and complete_logged_days == logged_days
            )

            result[key] = {
                "unit": "g",
                "daily_values": daily_values,
                "total": (
                    round(partial_total, 4)
                    if aggregate_complete
                    else None
                ),
                "available": aggregate_complete,
                "logged_days": logged_days,
                "complete_logged_days": complete_logged_days,
            }

        return result

    @staticmethod
    def _build_data_quality_summary(summaries):
        days_without_meals = 0
        days_with_meals = 0
        days_with_incomplete_nutrients = 0
        days_with_incomplete_energy = 0
        days_with_incomplete_food_groups = 0
        days_with_invalid_quantities = 0
        days_with_invalid_meal_types = 0
        days_with_invalid_food_records = 0
        days_with_duplicate_entries = 0

        for summary in summaries:
            quality = summary["data_quality"]

            if not quality["has_logged_foods"]:
                days_without_meals += 1
                continue

            days_with_meals += 1

            if any(
                not nutrient["complete"]
                for nutrient in summary["daily_totals"].values()
            ):
                days_with_incomplete_nutrients += 1

            if (
                summary["daily_calorie_progress"]["status"]
                == "incomplete_nutrient_data"
            ):
                days_with_incomplete_energy += 1

            if not quality["food_group_measurements_available"]:
                days_with_incomplete_food_groups += 1

            if not quality["quantities_valid"]:
                days_with_invalid_quantities += 1

            if not quality["meal_types_valid"]:
                days_with_invalid_meal_types += 1

            if not quality["food_records_valid"]:
                days_with_invalid_food_records += 1

            if quality["duplicate_entries_detected"]:
                days_with_duplicate_entries += 1

        return {
            "total_days": len(summaries),
            "days_with_meals": days_with_meals,
            "days_without_meals": days_without_meals,
            "days_with_incomplete_nutrients": (
                days_with_incomplete_nutrients
            ),
            "days_with_incomplete_energy": (
                days_with_incomplete_energy
            ),
            "days_with_incomplete_food_groups": (
                days_with_incomplete_food_groups
            ),
            "days_with_invalid_quantities": (
                days_with_invalid_quantities
            ),
            "days_with_invalid_meal_types": (
                days_with_invalid_meal_types
            ),
            "days_with_invalid_food_records": (
                days_with_invalid_food_records
            ),
            "days_with_duplicate_entries": (
                days_with_duplicate_entries
            ),
        }

    def get_date_range_report(
        self,
        user_id,
        start_date,
        end_date,
    ):
        """Generate a date-range report for the authenticated user."""

        self._validate_user_id(user_id)

        dates = self._get_date_range(
            start_date,
            end_date,
        )

        authorized_user_id = self.session_manager.authorize_user(
            user_id
        )

        daily_summaries = [
            self.daily_summary_service.get_daily_summary(
                authorized_user_id,
                meal_date,
            )
            for meal_date in dates
        ]

        total_logged_food_count = sum(
            summary["food_count"]
            for summary in daily_summaries
        )

        days_with_meals = sum(
            1
            for summary in daily_summaries
            if self._get_logged_entry_count(summary) > 0
        )

        return {
            "user_id": authorized_user_id,
            "user_name": daily_summaries[0]["user_name"],
            "start_date": dates[0],
            "end_date": dates[-1],
            "day_count": len(dates),
            "total_logged_food_count": total_logged_food_count,
            "days_with_meals": days_with_meals,
            "days_without_meals": len(dates) - days_with_meals,
            "daily_reports": daily_summaries,
            "calorie_trends": self._build_calorie_trend(
                daily_summaries
            ),
            "nutrient_trends": self._build_nutrient_trends(
                daily_summaries
            ),
            "meal_distribution": self._build_meal_distribution(
                daily_summaries
            ),
            "food_group_trends": self._build_food_group_trends(
                daily_summaries
            ),
            "data_quality": self._build_data_quality_summary(
                daily_summaries
            ),
        }
