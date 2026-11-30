import math
from datetime import date

from src.nutrition_expert.database.db_manager import DatabaseManager


class MealLogService:
    """Manages meal records for the authenticated user."""

    VALID_MEAL_TYPES = {
        "breakfast",
        "lunch",
        "dinner",
        "snack",
    }

    def __init__(self, database_manager=None, session_manager=None):
        if session_manager is None:
            raise ValueError(
                "A SessionManager is required to manage meal logs."
            )

        self.database = database_manager or DatabaseManager()
        self.session_manager = session_manager

    @staticmethod
    def _validate_positive_id(value, field_name):
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value <= 0
        ):
            raise ValueError(
                f"{field_name} must be a positive integer."
            )

    @staticmethod
    def _validate_quantity(quantity_grams):
        if isinstance(quantity_grams, bool):
            raise ValueError("Quantity must be a valid number.")

        if not isinstance(quantity_grams, (int, float)):
            raise ValueError("Quantity must be a number.")

        if (
            not math.isfinite(quantity_grams)
            or quantity_grams <= 0
        ):
            raise ValueError(
                "Quantity must be a finite positive number."
            )

        return float(quantity_grams)

    @classmethod
    def _validate_meal_type(cls, meal_type):
        if not isinstance(meal_type, str):
            raise ValueError("Meal type must be a string.")

        meal_type = meal_type.strip().lower()

        if meal_type not in cls.VALID_MEAL_TYPES:
            raise ValueError(
                "Invalid meal type. Choose breakfast, lunch, "
                "dinner, or snack."
            )

        return meal_type

    @staticmethod
    def _validate_meal_date(meal_date):
        if not isinstance(meal_date, str):
            raise ValueError(
                "Meal date must be a string in YYYY-MM-DD format."
            )

        try:
            parsed_date = date.fromisoformat(meal_date)
        except ValueError:
            raise ValueError(
                "Invalid meal date. Use YYYY-MM-DD format."
            )

        if parsed_date.isoformat() != meal_date:
            raise ValueError(
                "Meal date must use YYYY-MM-DD format."
            )

        return meal_date

    def _authorize_user(self, user_id):
        """Ensure the requested user is the authenticated user."""
        return self.session_manager.authorize_user(user_id)

    def create_meal_log(
        self,
        user_id,
        food_id,
        quantity_grams,
        meal_type,
        meal_date,
    ):
        """Record a food consumed by the authenticated user."""

        self._validate_positive_id(user_id, "User ID")
        self._validate_positive_id(food_id, "Food ID")

        quantity_grams = self._validate_quantity(quantity_grams)
        meal_type = self._validate_meal_type(meal_type)
        meal_date = self._validate_meal_date(meal_date)

        authorized_user_id = self._authorize_user(user_id)

        connection = self.database.get_connection()

        try:
            with connection:
                user = connection.execute(
                    """
                    SELECT user_id
                    FROM user_profiles
                    WHERE user_id = ?
                    """,
                    (authorized_user_id,),
                ).fetchone()

                if user is None:
                    raise ValueError("User profile does not exist.")

                food = connection.execute(
                    """
                    SELECT food_id
                    FROM foods
                    WHERE food_id = ?
                      AND is_active = 1
                    """,
                    (food_id,),
                ).fetchone()

                if food is None:
                    raise ValueError(
                        "Food does not exist or is inactive."
                    )

                cursor = connection.execute(
                    """
                    INSERT INTO meal_logs (
                        user_id,
                        food_id,
                        quantity_grams,
                        meal_type,
                        meal_date
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        authorized_user_id,
                        food_id,
                        quantity_grams,
                        meal_type,
                        meal_date,
                    ),
                )

                return cursor.lastrowid

        finally:
            connection.close()

    def get_user_meal_logs(self, user_id, meal_date=None):
        """Retrieve meal records belonging to the authenticated user."""

        self._validate_positive_id(user_id, "User ID")

        if meal_date is not None:
            meal_date = self._validate_meal_date(meal_date)

        authorized_user_id = self._authorize_user(user_id)

        connection = self.database.get_connection()

        try:
            user = connection.execute(
                """
                SELECT user_id
                FROM user_profiles
                WHERE user_id = ?
                """,
                (authorized_user_id,),
            ).fetchone()

            if user is None:
                raise ValueError("User profile does not exist.")

            query = """
                SELECT
                    ml.meal_id,
                    ml.user_id,
                    ml.food_id,
                    f.name AS food_name,
                    f.category AS food_category,
                    f.preparation AS food_preparation,
                    ml.quantity_grams,
                    ml.meal_type,
                    ml.meal_date
                FROM meal_logs ml
                JOIN foods f
                    ON ml.food_id = f.food_id
                WHERE ml.user_id = ?
            """

            parameters = [authorized_user_id]

            if meal_date is not None:
                query += " AND ml.meal_date = ?"
                parameters.append(meal_date)

            query += """
                ORDER BY
                    ml.meal_date DESC,
                    CASE ml.meal_type
                        WHEN 'breakfast' THEN 1
                        WHEN 'lunch' THEN 2
                        WHEN 'dinner' THEN 3
                        WHEN 'snack' THEN 4
                        ELSE 5
                    END,
                    ml.meal_id DESC
            """

            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

            return [dict(row) for row in rows]

        finally:
            connection.close()

    def update_meal_log(
        self,
        user_id,
        meal_id,
        quantity_grams=None,
        meal_type=None,
        meal_date=None,
        food_id=None,
    ):
        """Update a meal only when it belongs to the authenticated user."""

        self._validate_positive_id(user_id, "User ID")
        self._validate_positive_id(meal_id, "Meal ID")

        updates = {}

        if quantity_grams is not None:
            updates["quantity_grams"] = self._validate_quantity(
                quantity_grams
            )

        if meal_type is not None:
            updates["meal_type"] = self._validate_meal_type(
                meal_type
            )

        if meal_date is not None:
            updates["meal_date"] = self._validate_meal_date(
                meal_date
            )

        if food_id is not None:
            self._validate_positive_id(food_id, "Food ID")
            updates["food_id"] = food_id

        if not updates:
            raise ValueError(
                "Provide at least one field to update."
            )

        authorized_user_id = self._authorize_user(user_id)

        connection = self.database.get_connection()

        try:
            with connection:
                existing = connection.execute(
                    """
                    SELECT meal_id
                    FROM meal_logs
                    WHERE meal_id = ?
                      AND user_id = ?
                    """,
                    (meal_id, authorized_user_id),
                ).fetchone()

                if existing is None:
                    return False

                if "food_id" in updates:
                    food = connection.execute(
                        """
                        SELECT food_id
                        FROM foods
                        WHERE food_id = ?
                          AND is_active = 1
                        """,
                        (updates["food_id"],),
                    ).fetchone()

                    if food is None:
                        raise ValueError(
                            "Food does not exist or is inactive."
                        )

                set_clause = ", ".join(
                    f"{column} = ?" for column in updates
                )

                values = list(updates.values())
                values.extend([meal_id, authorized_user_id])

                connection.execute(
                    f"""
                    UPDATE meal_logs
                    SET {set_clause}
                    WHERE meal_id = ?
                      AND user_id = ?
                    """,
                    values,
                )

                return True

        finally:
            connection.close()

    def delete_meal_log(self, user_id, meal_id):
        """Delete a meal only when it belongs to the authenticated user."""

        self._validate_positive_id(user_id, "User ID")
        self._validate_positive_id(meal_id, "Meal ID")

        authorized_user_id = self._authorize_user(user_id)

        connection = self.database.get_connection()

        try:
            with connection:
                cursor = connection.execute(
                    """
                    DELETE FROM meal_logs
                    WHERE meal_id = ?
                      AND user_id = ?
                    """,
                    (meal_id, authorized_user_id),
                )

                return cursor.rowcount > 0

        finally:
            connection.close()