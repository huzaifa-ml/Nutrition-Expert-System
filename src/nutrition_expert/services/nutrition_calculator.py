
import math


class NutritionCalculator:
    """
    Calculates estimated energy requirements for adults aged 18–60.

    Uses:
    - BMI formula
    - Mifflin-St Jeor BMR equation
    - Activity multipliers for TDEE
    - Goal-based calorie adjustments

    These calculations are estimates, not medical prescriptions.
    """

    ACTIVITY_MULTIPLIERS = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "very_active": 1.725,
        "extra_active": 1.9,
    }

    VALID_SEXES = {"male", "female"}

    VALID_GOALS = {
        "maintenance",
        "weight_gain",
        "weight_loss",
        "sports_nutrition",
    }

    def calculate_bmi(self, weight_kg, height_cm):
        self._validate_positive(weight_kg, "Weight")
        self._validate_positive(height_cm, "Height")

        height_m = height_cm / 100

        return round(weight_kg / (height_m ** 2), 2)

    def get_bmi_category(self, bmi):
        self._validate_positive(bmi, "BMI")

        if bmi < 18.5:
            return "underweight"
        elif bmi < 25:
            return "normal_weight"
        elif bmi < 30:
            return "overweight"
        else:
            return "obesity_range"

    def calculate_bmr(self, age, sex, weight_kg, height_cm):
        self._validate_age(age)
        self._validate_positive(weight_kg, "Weight")
        self._validate_positive(height_cm, "Height")

        sex = self._validate_string(sex, "Sex")

        sex = sex.strip().lower()

        if sex == "male":
            adjustment = 5
        elif sex == "female":
            adjustment = -161
        else:
            raise ValueError(
                "Sex must be 'male' or 'female' for this equation."
            )

        bmr = (
            (10 * weight_kg)
            + (6.25 * height_cm)
            - (5 * age)
            + adjustment
        )

        if not math.isfinite(bmr) or bmr <= 0:
            raise ValueError("Calculated BMR must be a positive finite number.")

        return round(bmr, 2)

    def calculate_tdee(self, bmr, activity_level):
        self._validate_positive(bmr, "BMR")

        activity_level = self._validate_string(
            activity_level,
            "Activity level"
        )

        activity_level = activity_level.strip().lower()

        if activity_level not in self.ACTIVITY_MULTIPLIERS:
            raise ValueError(
                f"Invalid activity level: {activity_level}. "
                f"Choose from {list(self.ACTIVITY_MULTIPLIERS.keys())}."
            )

        tdee = bmr * self.ACTIVITY_MULTIPLIERS[activity_level]

        if not math.isfinite(tdee) or tdee <= 0:
            raise ValueError("Calculated TDEE must be a positive finite number.")

        return round(tdee, 2)

    def calculate_calorie_target(self, tdee, goal, bmi=None):
        self._validate_positive(tdee, "TDEE")

        goal = self._validate_string(goal, "Goal")
        goal = goal.strip().lower()

        if goal not in self.VALID_GOALS:
            raise ValueError(
                "Goal must be maintenance, weight_gain, "
                "weight_loss or sports_nutrition."
            )

        if goal == "maintenance":
            target = tdee

        elif goal == "weight_gain":
            target = tdee + 300

        elif goal == "weight_loss":

            if bmi is None:
                raise ValueError(
                    "BMI is required to calculate a weight-loss target."
                )

            self._validate_positive(bmi, "BMI")

            if bmi < 18.5:
                return None

            target = tdee - 400

        else:
            target = tdee

        if not math.isfinite(target) or target <= 0:
            raise ValueError(
                "Calculated calorie target must be a positive number."
            )

        return round(target, 2)

    def calculate_profile(
        self,
        age,
        sex,
        weight_kg,
        height_cm,
        activity_level,
        goal,
    ):
        self._validate_age(age)
        self._validate_positive(weight_kg, "Weight")
        self._validate_positive(height_cm, "Height")

        sex = self._validate_string(sex, "Sex").strip().lower()

        if sex not in self.VALID_SEXES:
            raise ValueError(
                "Sex must be 'male' or 'female' for this equation."
            )

        activity_level = self._validate_string(
            activity_level,
            "Activity level"
        ).strip().lower()

        goal = self._validate_string(goal, "Goal").strip().lower()

        if goal not in self.VALID_GOALS:
            raise ValueError(
                "Invalid goal. Choose maintenance, weight_gain, "
                "weight_loss or sports_nutrition."
            )

        bmi = self.calculate_bmi(weight_kg, height_cm)

        bmr = self.calculate_bmr(
            age,
            sex,
            weight_kg,
            height_cm,
        )

        tdee = self.calculate_tdee(
            bmr,
            activity_level,
        )

        calorie_target = self.calculate_calorie_target(
            tdee,
            goal,
            bmi,
        )

        calorie_target_status = "calculated"
        safety_message = None

        if goal == "weight_loss" and bmi < 18.5:
            calorie_target_status = "blocked_underweight"

            safety_message = (
                "A weight-loss calorie deficit has not been calculated "
                "because the BMI is below 18.5. Consider professional "
                "nutrition guidance before pursuing a weight-related goal."
            )

        return {
            "profile.age": age,
            "profile.sex": sex,
            "profile.weight_kg": weight_kg,
            "profile.height_cm": height_cm,
            "profile.activity_level": activity_level,
            "profile.goal": goal,
            "nutrition.bmi": bmi,
            "nutrition.bmi_category": self.get_bmi_category(bmi),
            "nutrition.bmr": bmr,
            "nutrition.tdee": tdee,
            "nutrition.daily_calorie_target": calorie_target,
            "nutrition.calorie_target_status": calorie_target_status,
            "nutrition.safety_message": safety_message,
        }

    @staticmethod
    def _validate_string(value, field_name):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} must be a non-empty string.")

        return value

    @staticmethod
    def _validate_positive(value, field_name):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(
                f"{field_name} must be a positive finite number."
            )

    @staticmethod
    def _validate_age(age):
        if (
            isinstance(age, bool)
            or not isinstance(age, int)
            or not 18 <= age <= 60
        ):
            raise ValueError("Age must be between 18 and 60 years.")
