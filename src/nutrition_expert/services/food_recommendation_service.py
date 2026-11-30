import math
from statistics import median

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.nutrition_assessment_service import (
    NutritionAssessmentService,
)


class FoodRecommendationService:
    """
    Generates explainable, goal-aware food recommendations.

    Uses:
    - Authenticated nutrition assessments.
    - Combined allergy and dietary filtering.
    - Nutrient values stored in SQLite.
    - Configurable serving sizes.
    - Transparent, goal-specific ranking criteria.

    Recommendations are general nutrition information,
    not medical prescriptions.
    """

    ENERGY = "Energy"
    PROTEIN = "Protein"
    CARBOHYDRATES = "Carbohydrates"
    FIBER = "Dietary Fiber"

    VALID_GOALS = {
        "weight_gain",
        "weight_loss",
        "maintenance",
        "sports_nutrition",
    }

    def __init__(
        self,
        database_manager=None,
        session_manager=None,
        assessment_service=None,
    ):
        if session_manager is None and assessment_service is None:
            raise ValueError(
                "A SessionManager or authenticated "
                "NutritionAssessmentService is required."
            )

        self.database = database_manager or DatabaseManager()

        if assessment_service is not None:
            if session_manager is not None:
                if assessment_service.session_manager is not session_manager:
                    raise ValueError(
                        "The assessment service must use the same "
                        "SessionManager."
                    )

            self.assessment_service = assessment_service
            self.session_manager = assessment_service.session_manager

        else:
            self.session_manager = session_manager

            self.assessment_service = NutritionAssessmentService(
                database_manager=self.database,
                session_manager=self.session_manager,
            )

    def get_recommendations(
        self,
        user_id,
        serving_grams=100,
        limit=10,
    ):
        """Generate food recommendations for the authenticated user."""

        self._validate_serving_size(serving_grams)
        self._validate_limit(limit)

        # The assessment service enforces session ownership.
        assessment = self.assessment_service.generate_assessment(
            user_id
        )

        calculations = assessment["calculations"]
        food_filter = assessment["food_filter"]

        goal = calculations["profile.goal"]

        if goal not in self.VALID_GOALS:
            raise ValueError(
                f"Unsupported nutrition goal: {goal}"
            )

        safety_messages = list(
            assessment.get("safety_messages", [])
        )

        # Prevent weight-loss recommendations when the calorie
        # deficit has been blocked due to underweight BMI.
        if (
            goal == "weight_loss"
            and calculations["nutrition.calorie_target_status"]
            == "blocked_underweight"
        ):
            return self._build_result(
                user_id=user_id,
                goal=goal,
                serving_grams=serving_grams,
                calorie_target=calculations[
                    "nutrition.daily_calorie_target"
                ],
                recommendations=[],
                safety_messages=safety_messages,
                status="goal_restricted",
                candidate_count=food_filter[
                    "combined_candidate_count"
                ],
            )

        candidates = food_filter["combined_candidate_foods"]

        if not candidates:
            return self._build_result(
                user_id=user_id,
                goal=goal,
                serving_grams=serving_grams,
                calorie_target=calculations[
                    "nutrition.daily_calorie_target"
                ],
                recommendations=[],
                safety_messages=safety_messages,
                status="no_candidates",
                candidate_count=0,
            )

        nutrient_catalog = self._get_nutrient_catalog()

        food_ids = [
            food["food_id"]
            for food in candidates
        ]

        nutrient_records = self._get_food_nutrients(
            food_ids,
            nutrient_catalog,
            serving_grams,
        )

        foods = []
        foods_without_energy = []

        for candidate in candidates:
            food = dict(candidate)

            food["serving_grams"] = serving_grams

            food["nutrients"] = nutrient_records.get(
                food["food_id"],
                self._empty_nutrients(nutrient_catalog),
            )

            energy = self._get_nutrient_value(
                food,
                self.ENERGY,
            )

            if energy is None:
                foods_without_energy.append(food["name"])
                continue

            foods.append(food)

        if foods_without_energy:
            safety_messages.append({
                "source": "nutrient_data",
                "message": (
                    "Some foods were excluded from recommendations "
                    "because their energy values are unavailable: "
                    + ", ".join(foods_without_energy)
                ),
            })

        if not foods:
            return self._build_result(
                user_id=user_id,
                goal=goal,
                serving_grams=serving_grams,
                calorie_target=calculations[
                    "nutrition.daily_calorie_target"
                ],
                recommendations=[],
                safety_messages=safety_messages,
                status="insufficient_nutrient_data",
                candidate_count=len(candidates),
            )

        medians = self._calculate_medians(foods)

        foods.sort(
            key=lambda food: self._get_ranking_key(
                food,
                goal,
                medians,
            )
        )

        recommendations = []

        for rank, food in enumerate(foods[:limit], start=1):
            recommendations.append({
                "rank": rank,
                "food_id": food["food_id"],
                "name": food["name"],
                "category": food["category"],
                "preparation": food["preparation"],
                "dietary_type": food["dietary_type"],
                "serving_grams": serving_grams,
                "nutrients": food["nutrients"],
                "explanation": self._generate_explanation(
                    food,
                    goal,
                    medians,
                ),
            })

        return self._build_result(
            user_id=user_id,
            goal=goal,
            serving_grams=serving_grams,
            calorie_target=calculations[
                "nutrition.daily_calorie_target"
            ],
            recommendations=recommendations,
            safety_messages=safety_messages,
            status="success",
            candidate_count=len(candidates),
        )

    def _get_nutrient_catalog(self):
        """Retrieve all registered nutrients."""

        connection = self.database.get_connection()

        try:
            rows = connection.execute("""
                SELECT nutrient_id, name, unit
                FROM nutrients
                ORDER BY nutrient_id
            """).fetchall()

            return {
                row["name"]: {
                    "nutrient_id": row["nutrient_id"],
                    "unit": row["unit"],
                }
                for row in rows
            }

        finally:
            connection.close()

    def _get_food_nutrients(
        self,
        food_ids,
        nutrient_catalog,
        serving_grams,
    ):
        """Retrieve nutrient values for the requested serving size."""

        if not food_ids:
            return {}

        placeholders = ",".join("?" for _ in food_ids)

        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                f"""
                SELECT
                    fn.food_id,
                    n.name AS nutrient_name,
                    n.unit,
                    fn.amount,
                    fn.basis_grams,
                    fn.source_id

                FROM food_nutrients fn

                JOIN nutrients n
                    ON fn.nutrient_id = n.nutrient_id

                WHERE fn.food_id IN ({placeholders})
                """,
                tuple(food_ids),
            ).fetchall()

            result = {}

            for row in rows:
                food_id = row["food_id"]
                nutrient_name = row["nutrient_name"]

                amount = float(row["amount"])
                basis_grams = float(row["basis_grams"])

                if (
                    not math.isfinite(amount)
                    or amount < 0
                    or not math.isfinite(basis_grams)
                    or basis_grams <= 0
                ):
                    raise ValueError(
                        "Invalid nutrient data found for "
                        f"food ID {food_id}: {nutrient_name}."
                    )

                serving_amount = (
                    amount * serving_grams / basis_grams
                )

                result.setdefault(food_id, {})[
                    nutrient_name
                ] = {
                    "amount": round(serving_amount, 2),
                    "unit": row["unit"],
                    "source_id": row["source_id"],
                    "known": True,
                }

            for food_id in food_ids:
                result.setdefault(
                    food_id,
                    self._empty_nutrients(nutrient_catalog),
                )

                for nutrient_name, details in nutrient_catalog.items():
                    result[food_id].setdefault(
                        nutrient_name,
                        {
                            "amount": None,
                            "unit": details["unit"],
                            "source_id": None,
                            "known": False,
                        },
                    )

            return result

        finally:
            connection.close()

    @staticmethod
    def _empty_nutrients(nutrient_catalog):
        """Represent unavailable nutrient values explicitly."""

        return {
            name: {
                "amount": None,
                "unit": details["unit"],
                "source_id": None,
                "known": False,
            }
            for name, details in nutrient_catalog.items()
        }

    @staticmethod
    def _get_nutrient_value(food, nutrient_name):
        """Return a numeric nutrient value or None."""

        nutrient = food["nutrients"].get(nutrient_name)

        if nutrient is None:
            return None

        return nutrient["amount"]

    def _calculate_medians(self, foods):
        """Calculate comparison medians for available nutrients."""

        nutrient_names = [
            self.ENERGY,
            self.PROTEIN,
            self.CARBOHYDRATES,
            self.FIBER,
        ]

        medians = {}

        for nutrient_name in nutrient_names:
            values = [
                self._get_nutrient_value(food, nutrient_name)
                for food in foods
            ]

            values = [
                value
                for value in values
                if value is not None
            ]

            medians[nutrient_name] = (
                median(values)
                if values
                else None
            )

        return medians

    @staticmethod
    def _get_nutrient_density(food, nutrient_name):
        """Calculate nutrient contribution per 100 kcal."""

        energy = food["nutrients"].get(
            "Energy", {}
        ).get("amount")

        nutrient = food["nutrients"].get(
            nutrient_name, {}
        ).get("amount")

        if (
            energy is None
            or energy <= 0
            or nutrient is None
        ):
            return None

        return (nutrient / energy) * 100

    def _get_ranking_key(self, food, goal, medians):
        """Rank foods using transparent, goal-specific criteria."""

        energy = self._get_nutrient_value(food, self.ENERGY)
        protein = self._get_nutrient_value(food, self.PROTEIN)
        carbohydrates = self._get_nutrient_value(
            food,
            self.CARBOHYDRATES,
        )

        protein_density = self._get_nutrient_density(
            food,
            self.PROTEIN,
        )

        fiber_density = self._get_nutrient_density(
            food,
            self.FIBER,
        )

        def descending(value):
            return (
                value is None,
                -(value if value is not None else 0),
            )

        def ascending(value):
            return (
                value is None,
                value if value is not None else 0,
            )

        if goal == "weight_gain":
            criteria = (
                descending(energy),
                descending(protein),
            )

        elif goal == "weight_loss":
            criteria = (
                descending(protein_density),
                descending(fiber_density),
                ascending(energy),
            )

        elif goal == "maintenance":
            energy_median = medians[self.ENERGY]

            energy_distance = (
                abs(energy - energy_median)
                if energy is not None and energy_median is not None
                else None
            )

            criteria = (
                ascending(energy_distance),
                descending(protein_density),
                descending(fiber_density),
            )

        else:
            criteria = (
                descending(carbohydrates),
                descending(protein),
                descending(energy),
            )

        return criteria + (food["name"].casefold(),)

    def _generate_explanation(self, food, goal, medians):
        """Explain recommendations using actual nutrient values."""

        explanations = []

        energy = self._get_nutrient_value(food, self.ENERGY)
        protein = self._get_nutrient_value(food, self.PROTEIN)
        carbohydrates = self._get_nutrient_value(
            food,
            self.CARBOHYDRATES,
        )

        protein_density = self._get_nutrient_density(
            food,
            self.PROTEIN,
        )

        fiber_density = self._get_nutrient_density(
            food,
            self.FIBER,
        )

        serving = food["serving_grams"]

        if energy is not None:
            explanations.append(
                f"Provides {energy} kcal per {serving:g} g serving."
            )

        if goal == "weight_gain":
            if protein is not None:
                explanations.append(
                    f"Provides {protein} g of protein per serving."
                )

            energy_median = medians[self.ENERGY]

            if (
                energy is not None
                and energy_median is not None
                and energy >= energy_median
            ):
                explanations.append(
                    "Provides energy above the median "
                    "among eligible foods."
                )

        elif goal == "weight_loss":
            if protein_density is not None:
                explanations.append(
                    f"Provides {protein_density:.2f} g of protein "
                    "per 100 kcal."
                )

            if fiber_density is not None:
                explanations.append(
                    f"Provides {fiber_density:.2f} g of dietary "
                    "fiber per 100 kcal."
                )

        elif goal == "maintenance":
            energy_median = medians[self.ENERGY]

            if energy is not None and energy_median is not None:
                explanations.append(
                    "Its energy content is "
                    f"{abs(energy - energy_median):.2f} kcal "
                    "from the median among eligible foods."
                )

            if protein_density is not None:
                explanations.append(
                    f"Provides {protein_density:.2f} g of protein "
                    "per 100 kcal."
                )

            if fiber_density is not None:
                explanations.append(
                    f"Provides {fiber_density:.2f} g of dietary "
                    "fiber per 100 kcal."
                )

        else:
            if carbohydrates is not None:
                explanations.append(
                    f"Provides {carbohydrates} g of carbohydrates "
                    "per serving."
                )

            if protein is not None:
                explanations.append(
                    f"Provides {protein} g of protein per serving."
                )

        if not explanations:
            explanations.append(
                "Ranked using the available nutrient information."
            )

        return explanations

    @staticmethod
    def _validate_serving_size(serving_grams):
        if (
            isinstance(serving_grams, bool)
            or not isinstance(serving_grams, (int, float))
            or not math.isfinite(serving_grams)
            or serving_grams <= 0
        ):
            raise ValueError(
                "Serving size must be a finite positive number."
            )

    @staticmethod
    def _validate_limit(limit):
        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit <= 0
        ):
            raise ValueError(
                "Recommendation limit must be a positive integer."
            )

    @staticmethod
    def _build_result(
        user_id,
        goal,
        serving_grams,
        calorie_target,
        recommendations,
        safety_messages,
        status,
        candidate_count,
    ):
        return {
            "user_id": user_id,
            "goal": goal,
            "status": status,
            "serving_grams": serving_grams,
            "daily_calorie_target_kcal": calorie_target,
            "candidate_count": candidate_count,
            "recommendation_count": len(recommendations),
            "recommendations": recommendations,
            "safety_messages": safety_messages,
            "disclaimer": (
                "These are general food suggestions based on the "
                "available database and estimated nutritional needs. "
                "They are not medical prescriptions. Allergen safety "
                "cannot be guaranteed where ingredient or cross-contact "
                "information is incomplete."
            ),
        }