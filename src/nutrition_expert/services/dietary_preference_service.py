from src.nutrition_expert.database.db_manager import DatabaseManager


class DietaryPreferenceService:
    """
    Manages authenticated users' dietary preferences.

    Each user can have only one active diet_type.
    Other preference categories can have multiple entries.
    """

    VALID_PREFERENCE_TYPES = {
        "diet_type",
        "food_restriction",
        "food_preference",
    }

    VALID_DIET_TYPES = {
        "vegetarian",
        "non_vegetarian",
    }

    def __init__(self, database_manager=None, session_manager=None):
        if session_manager is None:
            raise ValueError(
                "A SessionManager is required to manage dietary preferences."
            )

        self.database = database_manager or DatabaseManager()
        self.session_manager = session_manager

    @staticmethod
    def _validate_user_id(user_id):
        if (
            isinstance(user_id, bool)
            or not isinstance(user_id, int)
            or user_id <= 0
        ):
            raise ValueError("User ID must be a positive integer.")

    def _validate_preference(self, preference_type, preference_value):
        if not isinstance(preference_type, str):
            raise ValueError("Preference type must be a string.")

        if not isinstance(preference_value, str):
            raise ValueError("Preference value must be a string.")

        preference_type = preference_type.strip().casefold()
        preference_value = preference_value.strip().casefold()

        if preference_type not in self.VALID_PREFERENCE_TYPES:
            raise ValueError(
                f"Invalid preference type: {preference_type}"
            )

        if not preference_value:
            raise ValueError("Preference value cannot be empty.")

        if (
            preference_type == "diet_type"
            and preference_value not in self.VALID_DIET_TYPES
        ):
            raise ValueError(
                f"Invalid diet type: {preference_value}"
            )

        return preference_type, preference_value

    def register_preference(
        self,
        user_id,
        preference_type,
        preference_value,
    ):
        """
        Register a preference for the authenticated user.

        A new diet_type replaces the previous one transactionally.
        """

        self._validate_user_id(user_id)

        preference_type, preference_value = (
            self._validate_preference(
                preference_type,
                preference_value,
            )
        )

        authorized_user_id = self.session_manager.authorize_user(
            user_id
        )

        connection = self.database.get_connection()

        try:
            user = connection.execute(
                """
                SELECT user_id
                FROM user_profiles
                WHERE user_id = ?
                """,
                (authorized_user_id,)
            ).fetchone()

            if user is None:
                raise ValueError(
                    f"User profile with ID {authorized_user_id} "
                    "does not exist."
                )

            if preference_type == "diet_type":
                connection.execute(
                    """
                    DELETE FROM user_dietary_preferences
                    WHERE user_id = ?
                    AND preference_type = 'diet_type'
                    """,
                    (authorized_user_id,)
                )

            cursor = connection.execute(
                """
                INSERT INTO user_dietary_preferences (
                    user_id,
                    preference_type,
                    preference_value
                )
                VALUES (?, ?, ?)
                """,
                (
                    authorized_user_id,
                    preference_type,
                    preference_value,
                )
            )

            preference_id = cursor.lastrowid

            connection.commit()

            return preference_id

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    def get_user_preferences(self, user_id):
        """Return preferences belonging to the authenticated user."""

        self._validate_user_id(user_id)

        authorized_user_id = self.session_manager.authorize_user(
            user_id
        )

        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                """
                SELECT
                    preference_id,
                    user_id,
                    preference_type,
                    preference_value
                FROM user_dietary_preferences
                WHERE user_id = ?
                ORDER BY preference_type, preference_value
                """,
                (authorized_user_id,)
            ).fetchall()

            return [dict(row) for row in rows]

        finally:
            connection.close()

    def remove_preference(
        self,
        user_id,
        preference_type,
        preference_value,
    ):
        """Remove a preference belonging to the authenticated user."""

        self._validate_user_id(user_id)

        preference_type, preference_value = (
            self._validate_preference(
                preference_type,
                preference_value,
            )
        )

        authorized_user_id = self.session_manager.authorize_user(
            user_id
        )

        connection = self.database.get_connection()

        try:
            user = connection.execute(
                """
                SELECT user_id
                FROM user_profiles
                WHERE user_id = ?
                """,
                (authorized_user_id,)
            ).fetchone()

            if user is None:
                raise ValueError(
                    f"User profile with ID {authorized_user_id} "
                    "does not exist."
                )

            cursor = connection.execute(
                """
                DELETE FROM user_dietary_preferences
                WHERE user_id = ?
                AND preference_type = ?
                AND preference_value = ?
                """,
                (
                    authorized_user_id,
                    preference_type,
                    preference_value,
                )
            )

            connection.commit()

            return cursor.rowcount > 0

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()