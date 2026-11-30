import math

from src.nutrition_expert.database.db_manager import DatabaseManager


class UserProfileService:
    """Manages the authenticated user's nutrition profile."""

    VALID_SEXES = {"male", "female"}

    VALID_ACTIVITY_LEVELS = {
        "sedentary",
        "light",
        "moderate",
        "very_active",
        "extra_active",
    }

    VALID_GOALS = {
        "maintenance",
        "weight_gain",
        "weight_loss",
        "sports_nutrition",
    }

    PROFILE_FIELDS = {
        "name",
        "age",
        "sex",
        "height_cm",
        "weight_kg",
        "activity_level",
        "goal",
    }

    def __init__(self, database_manager=None, session_manager=None):
        self.database = database_manager or DatabaseManager()
        self.session_manager = session_manager

    @staticmethod
    def _validate_user_id(user_id):
        if isinstance(user_id, bool) or not isinstance(user_id, int):
            raise ValueError("A valid user ID is required.")

        if user_id <= 0:
            raise ValueError("User ID must be positive.")

    def _authorize_user(self, user_id):
        """Verify that the requested profile belongs to the active user."""

        self._validate_user_id(user_id)

        if self.session_manager is None:
            raise RuntimeError(
                "An authenticated session is required to access profiles."
            )

        return self.session_manager.authorize_user(user_id)

    def _validate_profile_data(self, data):
        """Validate and normalize profile information."""

        name = data["name"]

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Name must not be empty.")

        age = data["age"]

        if isinstance(age, bool) or not isinstance(age, int):
            raise ValueError("Age must be a whole number.")

        if not 18 <= age <= 60:
            raise ValueError("Age must be between 18 and 60.")

        sex = data["sex"]

        if (
            not isinstance(sex, str)
            or sex.strip().lower() not in self.VALID_SEXES
        ):
            raise ValueError("Sex must be 'male' or 'female'.")

        activity_level = data["activity_level"]

        if (
            not isinstance(activity_level, str)
            or activity_level.strip().lower()
            not in self.VALID_ACTIVITY_LEVELS
        ):
            raise ValueError("Invalid activity level.")

        goal = data["goal"]

        if (
            not isinstance(goal, str)
            or goal.strip().lower() not in self.VALID_GOALS
        ):
            raise ValueError("Invalid nutrition goal.")

        if isinstance(data["height_cm"], bool):
            raise ValueError("Height must be a numeric value.")

        if isinstance(data["weight_kg"], bool):
            raise ValueError("Weight must be a numeric value.")

        try:
            height_cm = float(data["height_cm"])
            weight_kg = float(data["weight_kg"])
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Height and weight must be numeric.")

        if not math.isfinite(height_cm) or height_cm <= 0:
            raise ValueError("Height must be a positive finite number.")

        if not math.isfinite(weight_kg) or weight_kg <= 0:
            raise ValueError("Weight must be a positive finite number.")

        return {
            "name": name.strip(),
            "age": age,
            "sex": sex.strip().lower(),
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "activity_level": activity_level.strip().lower(),
            "goal": goal.strip().lower(),
        }

    def get_profile(self, user_id):
        """Retrieve the authenticated user's own profile."""

        authorized_user_id = self._authorize_user(user_id)

        connection = self.database.get_connection()

        try:
            row = connection.execute(
                """
                SELECT *
                FROM user_profiles
                WHERE user_id = ?
                """,
                (authorized_user_id,),
            ).fetchone()

            return dict(row) if row else None

        finally:
            connection.close()

    def update_profile(self, user_id, **updates):
        """Update selected fields of the authenticated user's profile."""

        authorized_user_id = self._authorize_user(user_id)

        if not updates:
            raise ValueError("At least one field must be provided.")

        invalid_fields = set(updates) - self.PROFILE_FIELDS

        if invalid_fields:
            raise ValueError(
                f"Invalid profile fields: {', '.join(sorted(invalid_fields))}"
            )

        connection = self.database.get_connection()

        try:
            existing = connection.execute(
                """
                SELECT *
                FROM user_profiles
                WHERE user_id = ?
                """,
                (authorized_user_id,),
            ).fetchone()

            if existing is None:
                return False

            profile = {
                field: existing[field]
                for field in self.PROFILE_FIELDS
            }

            profile.update(updates)
            profile = self._validate_profile_data(profile)

            connection.execute(
                """
                UPDATE user_profiles
                SET
                    name = ?,
                    age = ?,
                    sex = ?,
                    height_cm = ?,
                    weight_kg = ?,
                    activity_level = ?,
                    goal = ?
                WHERE user_id = ?
                """,
                (
                    profile["name"],
                    profile["age"],
                    profile["sex"],
                    profile["height_cm"],
                    profile["weight_kg"],
                    profile["activity_level"],
                    profile["goal"],
                    authorized_user_id,
                ),
            )

            connection.commit()
            return True

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()