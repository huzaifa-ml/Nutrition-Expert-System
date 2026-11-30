
from PySide6.QtCore import QSettings


class SessionManager:
    """
    Manages the currently authenticated user's session.

    The active user ID is stored locally so the session can be
    restored when the application is reopened.

    Passwords are never stored in application settings.
    """

    SETTINGS_ORGANIZATION = "NutritionExpertSystem"
    SETTINGS_APPLICATION = "NutritionExpertSystem"
    ACTIVE_USER_KEY = "authentication/active_user_id"

    def __init__(self, database_manager=None):
        self._current_user = None
        self.database = database_manager

        self._settings = QSettings(
            self.SETTINGS_ORGANIZATION,
            self.SETTINGS_APPLICATION,
        )

    def login(self, authenticated_profile):
        """
        Start and persist a session for an authenticated profile.

        The profile must come from AuthenticationService.authenticate().
        """

        if not isinstance(authenticated_profile, dict):
            raise ValueError("A valid authenticated profile is required.")

        user_id = authenticated_profile.get("user_id")

        if isinstance(user_id, bool) or not isinstance(user_id, int):
            raise ValueError("Authenticated profile has an invalid user ID.")

        if user_id <= 0:
            raise ValueError("Authenticated profile has an invalid user ID.")

        if self._current_user is not None:
            raise RuntimeError(
                "Another user is already logged in. Log out first."
            )

        self._current_user = authenticated_profile.copy()

        # Store only the account ID, never the password.
        self._settings.setValue(self.ACTIVE_USER_KEY, user_id)
        self._settings.sync()

        return True

    def restore_session(self):
        """
        Restore the previous session if its account still exists.

        Returns:
            bool: True if a valid session was restored, otherwise False.
        """

        if self.database is None:
            raise RuntimeError(
                "Database manager is required to restore a session."
            )

        if self._current_user is not None:
            return True

        saved_user_id = self._settings.value(
            self.ACTIVE_USER_KEY
        )

        if saved_user_id is None:
            return False

        try:
            user_id = int(saved_user_id)
        except (TypeError, ValueError):
            self._clear_saved_session()
            return False

        if user_id <= 0:
            self._clear_saved_session()
            return False

        connection = self.database.get_connection()

        try:
            row = connection.execute(
                """
                SELECT p.*
                FROM user_profiles AS p
                INNER JOIN user_credentials AS c
                    ON p.user_id = c.user_id
                WHERE p.user_id = ?
                """,
                (user_id,),
            ).fetchone()

            if row is None:
                self._clear_saved_session()
                return False

            profile = dict(row)

            # Restore the validated account into memory.
            self._current_user = profile

            return True

        finally:
            connection.close()

    def _clear_saved_session(self):
        """Remove the persisted account ID."""

        self._settings.remove(self.ACTIVE_USER_KEY)
        self._settings.sync()

    def logout(self):
        """End the current session and clear the saved account."""

        self._current_user = None
        self._clear_saved_session()

        return True

    def is_authenticated(self):
        """Check whether a user is currently logged in."""

        return self._current_user is not None

    def get_current_user(self):
        """Return a copy of the current user's profile."""

        if self._current_user is None:
            return None

        return self._current_user.copy()

    def get_current_user_id(self):
        """Return the active user's ID."""

        if self._current_user is None:
            raise RuntimeError("No user is logged in.")

        return self._current_user["user_id"]

    def require_authenticated_user(self):
        """Return the active user's ID or raise an error."""

        return self.get_current_user_id()

    def authorize_user(self, requested_user_id):
        """
        Verify that the requested user ID belongs to the active session.
        """

        if (
            isinstance(requested_user_id, bool)
            or not isinstance(requested_user_id, int)
            or requested_user_id <= 0
        ):
            raise ValueError("Invalid user ID.")

        authenticated_user_id = self.require_authenticated_user()

        if requested_user_id != authenticated_user_id:
            raise PermissionError(
                "Access denied. You cannot access another user's account."
            )

        return authenticated_user_id
