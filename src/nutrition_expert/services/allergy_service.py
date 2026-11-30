from src.nutrition_expert.database.db_manager import DatabaseManager


class AllergyService:
    """Manages allergies with authenticated user ownership."""

    VALID_SEVERITIES = {"mild", "moderate", "severe"}

    def __init__(self, database_manager=None, session_manager=None):
        if session_manager is None:
            raise ValueError(
                "A SessionManager is required to manage user allergies."
            )

        self.database = database_manager or DatabaseManager()
        self.session_manager = session_manager

    @staticmethod
    def _validate_user_id(user_id):
        """Validate a positive integer user ID."""

        if (
            isinstance(user_id, bool)
            or not isinstance(user_id, int)
            or user_id <= 0
        ):
            raise ValueError("A valid positive user ID is required.")

    @staticmethod
    def _validate_allergen_name(allergen_name):
        """Validate and normalize an allergen name."""

        if (
            not isinstance(allergen_name, str)
            or not allergen_name.strip()
        ):
            raise ValueError("Allergen name must not be empty.")

        return allergen_name.strip()

    def register_user_allergy(self, user_id, allergen_name, severity):
        """Register an allergy for the authenticated user."""

        self._validate_user_id(user_id)

        allergen_name = self._validate_allergen_name(allergen_name)

        if not isinstance(severity, str):
            raise ValueError(
                "Severity must be mild, moderate, or severe."
            )

        severity = severity.strip().lower()

        if severity not in self.VALID_SEVERITIES:
            raise ValueError(
                "Severity must be mild, moderate, or severe."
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
                    f"User ID {authorized_user_id} does not exist."
                )

            allergy = connection.execute(
                """
                SELECT allergy_id, allergen_name
                FROM allergies
                WHERE LOWER(allergen_name) = LOWER(?)
                """,
                (allergen_name,)
            ).fetchone()

            if allergy is None:
                raise ValueError(f"Unknown allergen: {allergen_name}")

            existing = connection.execute(
                """
                SELECT user_allergy_id
                FROM user_allergies
                WHERE user_id = ? AND allergy_id = ?
                """,
                (authorized_user_id, allergy["allergy_id"])
            ).fetchone()

            if existing is not None:
                raise ValueError(
                    f"{allergy['allergen_name']} is already registered "
                    "for this user."
                )

            cursor = connection.execute(
                """
                INSERT INTO user_allergies (
                    user_id,
                    allergy_id,
                    severity
                )
                VALUES (?, ?, ?)
                """,
                (authorized_user_id, allergy["allergy_id"], severity)
            )

            connection.commit()
            return cursor.lastrowid

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    def get_user_allergies(self, user_id):
        """Retrieve allergies belonging to the authenticated user."""

        self._validate_user_id(user_id)

        authorized_user_id = self.session_manager.authorize_user(
            user_id
        )

        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                """
                SELECT
                    ua.user_allergy_id,
                    ua.user_id,
                    a.allergy_id,
                    a.allergen_name,
                    a.category,
                    ua.severity
                FROM user_allergies ua
                JOIN allergies a
                    ON ua.allergy_id = a.allergy_id
                WHERE ua.user_id = ?
                ORDER BY a.allergen_name
                """,
                (authorized_user_id,)
            ).fetchall()

            return [dict(row) for row in rows]

        finally:
            connection.close()

    def remove_user_allergy(self, user_id, allergen_name):
        """Remove an allergy belonging to the authenticated user."""

        self._validate_user_id(user_id)

        allergen_name = self._validate_allergen_name(allergen_name)

        authorized_user_id = self.session_manager.authorize_user(
            user_id
        )

        connection = self.database.get_connection()

        try:
            cursor = connection.execute(
                """
                DELETE FROM user_allergies
                WHERE user_id = ?
                AND allergy_id = (
                    SELECT allergy_id
                    FROM allergies
                    WHERE LOWER(allergen_name) = LOWER(?)
                )
                """,
                (authorized_user_id, allergen_name)
            )

            connection.commit()
            return cursor.rowcount > 0

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()