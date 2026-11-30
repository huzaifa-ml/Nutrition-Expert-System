
import hashlib
import hmac
import re
import secrets
import sqlite3
import unicodedata

from datetime import datetime, timedelta, timezone

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService
)


class AuthenticationService:
    """Handles account registration, login, and password recovery."""

    HASH_ALGORITHM = "sha256"
    HASH_ITERATIONS = 600_000
    SALT_BYTES = 32
    HASH_BYTES = 32

    MIN_PASSWORD_LENGTH = 8
    MAX_PASSWORD_LENGTH = 128

    MIN_USERNAME_LENGTH = 3
    MAX_USERNAME_LENGTH = 30

    MAX_SECURITY_ANSWER_LENGTH = 200

    MAX_RECOVERY_ATTEMPTS = 5
    RECOVERY_LOCKOUT_MINUTES = 15
    RECOVERY_TOKEN_MINUTES = 5

    USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")

    SECURITY_QUESTIONS = {
        "first_school": "What was the name of your first school?",
        "childhood_friend": "What was the name of your childhood best friend?",
        "first_pet": "What was the name of your first pet?",
        "birth_city": "In which city were you born?",
        "favorite_teacher": "What was the name of your favorite teacher?",
        "favorite_childhood_food": "What was your favorite childhood food?",
        "childhood_nickname": "What was your childhood nickname?",
        "favorite_childhood_subject": "What was your favorite school subject?"
    }

    def __init__(self, database_manager=None, session_manager=None):

        self.database = database_manager or DatabaseManager()
        self.session_manager = session_manager

        self.profile_service = UserProfileService(
            database_manager=self.database
        )

        # Temporary, single-use password recovery tokens.
        self._verified_recoveries = {}

    # --------------------------------------------------
    # VALIDATION
    # --------------------------------------------------

    @staticmethod
    def _validate_user_id(user_id):

        if isinstance(user_id, bool) or not isinstance(user_id, int):
            raise ValueError("User ID must be a valid integer.")

        if user_id <= 0:
            raise ValueError("User ID must be greater than zero.")

    @classmethod
    def _validate_password(cls, password):

        if not isinstance(password, str):
            raise ValueError("Password must be a string.")

        if not (
            cls.MIN_PASSWORD_LENGTH
            <= len(password)
            <= cls.MAX_PASSWORD_LENGTH
        ):
            raise ValueError(
                f"Password must contain between "
                f"{cls.MIN_PASSWORD_LENGTH} and "
                f"{cls.MAX_PASSWORD_LENGTH} characters."
            )

    @classmethod
    def _validate_username(cls, username):

        if not isinstance(username, str):
            raise ValueError("Username must be a string.")

        username = username.strip().lower()

        if not (
            cls.MIN_USERNAME_LENGTH
            <= len(username)
            <= cls.MAX_USERNAME_LENGTH
        ):
            raise ValueError(
                f"Username must contain between "
                f"{cls.MIN_USERNAME_LENGTH} and "
                f"{cls.MAX_USERNAME_LENGTH} characters."
            )

        if not cls.USERNAME_PATTERN.fullmatch(username):
            raise ValueError(
                "Username can contain only letters, numbers, "
                "and underscores."
            )

        return username

    @classmethod
    def _normalize_security_answer(cls, answer):

        if not isinstance(answer, str):
            raise ValueError("Security answers must be text.")

        answer = unicodedata.normalize("NFKC", answer)
        answer = " ".join(answer.split())
        answer = answer.casefold()

        if not answer:
            raise ValueError(
                "Security answers cannot be empty."
            )

        if len(answer) > cls.MAX_SECURITY_ANSWER_LENGTH:
            raise ValueError(
                "Security answers cannot exceed "
                f"{cls.MAX_SECURITY_ANSWER_LENGTH} characters."
            )

        return answer

    def _validate_security_answers(self, security_answers):

        if not isinstance(security_answers, dict):
            raise ValueError(
                "Security answers must be provided as a dictionary."
            )

        if len(security_answers) != 3:
            raise ValueError(
                "You must select exactly three security questions."
            )

        normalized_answers = {}

        for question_key, answer in security_answers.items():

            if question_key not in self.SECURITY_QUESTIONS:
                raise ValueError(
                    "One or more selected security questions are invalid."
                )

            normalized_answers[question_key] = (
                self._normalize_security_answer(answer)
            )

        return normalized_answers

    def _authorize_account_access(self, user_id):
        """Ensure the requested account belongs to the active session."""

        self._validate_user_id(user_id)

        if self.session_manager is None:
            raise RuntimeError(
                "An authenticated session is required for this operation."
            )

        return self.session_manager.authorize_user(user_id)

    # --------------------------------------------------
    # PASSWORD AND SECURITY ANSWER HASHING
    # --------------------------------------------------

    @classmethod
    def _hash_value(cls, value, salt):

        return hashlib.pbkdf2_hmac(
            cls.HASH_ALGORITHM,
            value.encode("utf-8"),
            salt,
            cls.HASH_ITERATIONS,
            dklen=cls.HASH_BYTES
        ).hex()

    @classmethod
    def _hash_password(cls, password, salt):

        return cls._hash_value(password, salt)

    @classmethod
    def _verify_hash(cls, value, stored_hash, stored_salt):

        try:
            salt = bytes.fromhex(stored_salt)
            expected_hash = bytes.fromhex(stored_hash)

        except (TypeError, ValueError):
            return False

        if len(salt) != cls.SALT_BYTES:
            return False

        if len(expected_hash) != cls.HASH_BYTES:
            return False

        calculated_hash = cls._hash_value(value, salt)

        return hmac.compare_digest(
            calculated_hash,
            stored_hash
        )

    @classmethod
    def _verify_password(cls, password, stored_hash, stored_salt):

        return cls._verify_hash(
            password,
            stored_hash,
            stored_salt
        )

    # --------------------------------------------------
    # ACCOUNT REGISTRATION
    # --------------------------------------------------

    def create_account(
        self,
        name,
        age,
        sex,
        height_cm,
        weight_kg,
        activity_level,
        goal,
        password,
        username,
        security_answers
    ):
        """Create a profile and credentials atomically."""

        username = self._validate_username(username)
        self._validate_password(password)

        security_answers = self._validate_security_answers(
            security_answers
        )

        profile = self.profile_service._validate_profile_data({
            "name": name,
            "age": age,
            "sex": sex,
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "activity_level": activity_level,
            "goal": goal
        })

        password_salt = secrets.token_bytes(self.SALT_BYTES)

        password_hash = self._hash_password(
            password,
            password_salt
        )

        connection = self.database.get_connection()

        try:

            with connection:

                existing_username = connection.execute(
                    """
                    SELECT 1
                    FROM user_credentials
                    WHERE username = ? COLLATE NOCASE
                    """,
                    (username,)
                ).fetchone()

                if existing_username is not None:
                    raise ValueError(
                        "This username is already taken."
                    )

                cursor = connection.execute(
                    """
                    INSERT INTO user_profiles (
                        name,
                        age,
                        sex,
                        height_cm,
                        weight_kg,
                        activity_level,
                        goal
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        profile["name"],
                        profile["age"],
                        profile["sex"],
                        profile["height_cm"],
                        profile["weight_kg"],
                        profile["activity_level"],
                        profile["goal"]
                    )
                )

                user_id = cursor.lastrowid

                connection.execute(
                    """
                    INSERT INTO user_credentials (
                        user_id,
                        username,
                        password_hash,
                        password_salt
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        username,
                        password_hash,
                        password_salt.hex()
                    )
                )

                for question_number, (
                    question_key,
                    answer
                ) in enumerate(security_answers.items(), start=1):

                    answer_salt = secrets.token_bytes(
                        self.SALT_BYTES
                    )

                    answer_hash = self._hash_value(
                        answer,
                        answer_salt
                    )

                    connection.execute(
                        """
                        INSERT INTO user_security_questions (
                            user_id,
                            question_number,
                            question_key,
                            answer_hash,
                            answer_salt
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            user_id,
                            question_number,
                            question_key,
                            answer_hash,
                            answer_salt.hex()
                        )
                    )

            return user_id

        except sqlite3.IntegrityError as error:

            if "username" in str(error).lower():
                raise ValueError(
                    "This username is already taken."
                ) from error

            raise

        finally:
            connection.close()

    # --------------------------------------------------
    # ACCOUNT CREDENTIAL CHECK
    # --------------------------------------------------

    def has_credentials(self, user_id):
        """Check whether a profile has login credentials."""

        self._validate_user_id(user_id)

        connection = self.database.get_connection()

        try:

            result = connection.execute(
                """
                SELECT 1
                FROM user_credentials
                WHERE user_id = ?
                """,
                (user_id,)
            ).fetchone()

            return result is not None

        finally:
            connection.close()

    # --------------------------------------------------
    # LOGIN AUTHENTICATION
    # --------------------------------------------------

    def authenticate(self, username, password):
        """Authenticate using username and password only."""

        if not isinstance(username, str):
            return None

        username = username.strip()

        if not (
            self.MIN_USERNAME_LENGTH
            <= len(username)
            <= self.MAX_USERNAME_LENGTH
        ):
            return None

        if not isinstance(password, str):
            return None

        if not (
            self.MIN_PASSWORD_LENGTH
            <= len(password)
            <= self.MAX_PASSWORD_LENGTH
        ):
            return None

        connection = self.database.get_connection()

        try:

            row = connection.execute(
                """
                SELECT
                    p.*,
                    c.password_hash,
                    c.password_salt
                FROM user_profiles AS p
                INNER JOIN user_credentials AS c
                    ON p.user_id = c.user_id
                WHERE c.username = ? COLLATE NOCASE
                """,
                (username,)
            ).fetchone()

            if row is None:
                return None

            if not self._verify_password(
                password,
                row["password_hash"],
                row["password_salt"]
            ):
                return None

            profile = {
                key: row[key]
                for key in row.keys()
                if key not in {
                    "password_hash",
                    "password_salt"
                }
            }

            return profile

        finally:
            connection.close()

    # --------------------------------------------------
    # PASSWORD RECOVERY: QUESTION RETRIEVAL
    # --------------------------------------------------

    def get_security_questions(self, username):
        """Return the three selected security questions."""

        if not isinstance(username, str):
            return []

        username = username.strip()

        if not (
            self.MIN_USERNAME_LENGTH
            <= len(username)
            <= self.MAX_USERNAME_LENGTH
        ):
            return []

        connection = self.database.get_connection()

        try:

            credentials = connection.execute(
                """
                SELECT user_id
                FROM user_credentials
                WHERE username = ? COLLATE NOCASE
                """,
                (username,)
            ).fetchone()

            if credentials is None:
                return []

            rows = connection.execute(
                """
                SELECT question_key
                FROM user_security_questions
                WHERE user_id = ?
                ORDER BY question_number
                """,
                (credentials["user_id"],)
            ).fetchall()

            if len(rows) != 3:
                return []

            return [
                {
                    "question_key": row["question_key"],
                    "question_text": self.SECURITY_QUESTIONS[
                        row["question_key"]
                    ]
                }
                for row in rows
            ]

        finally:
            connection.close()

    # --------------------------------------------------
    # PASSWORD RECOVERY: ATTEMPT TRACKING
    # --------------------------------------------------

    @staticmethod
    def _current_utc_time():

        return datetime.now(timezone.utc)

    def _is_recovery_locked(self, connection, user_id, now):

        record = connection.execute(
            """
            SELECT failed_attempts, locked_until
            FROM password_recovery_attempts
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()

        if record is None:
            return False

        locked_until = record["locked_until"]

        if not locked_until:
            return False

        try:
            lock_time = datetime.fromisoformat(locked_until)

        except ValueError:
            return True

        if lock_time.tzinfo is None:
            lock_time = lock_time.replace(tzinfo=timezone.utc)

        if now < lock_time:
            return True

        connection.execute(
            """
            UPDATE password_recovery_attempts
            SET failed_attempts = 0,
                locked_until = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (user_id,)
        )

        return False

    def _record_failed_recovery_attempt(
        self,
        connection,
        user_id,
        now
    ):

        record = connection.execute(
            """
            SELECT failed_attempts
            FROM password_recovery_attempts
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()

        failed_attempts = (
            record["failed_attempts"] if record else 0
        )

        failed_attempts += 1

        locked_until = None

        if failed_attempts >= self.MAX_RECOVERY_ATTEMPTS:

            locked_until = (
                now + timedelta(
                    minutes=self.RECOVERY_LOCKOUT_MINUTES
                )
            ).isoformat()

        connection.execute(
            """
            INSERT INTO password_recovery_attempts (
                user_id,
                failed_attempts,
                locked_until,
                updated_at
            )
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)

            ON CONFLICT(user_id)
            DO UPDATE SET
                failed_attempts = excluded.failed_attempts,
                locked_until = excluded.locked_until,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                user_id,
                failed_attempts,
                locked_until
            )
        )

    # --------------------------------------------------
    # PASSWORD RECOVERY: VERIFY SECURITY ANSWERS
    # --------------------------------------------------

    def verify_security_answers(self, username, answers):
        """Verify at least two answers and issue a temporary token."""

        if not isinstance(username, str):
            return None

        username = username.strip()

        if not (
            self.MIN_USERNAME_LENGTH
            <= len(username)
            <= self.MAX_USERNAME_LENGTH
        ):
            return None

        try:
            normalized_answers = self._validate_security_answers(
                answers
            )

        except ValueError:
            return None

        connection = self.database.get_connection()

        verified_user_id = None
        now = self._current_utc_time()

        try:

            with connection:

                connection.execute("BEGIN IMMEDIATE")

                credentials = connection.execute(
                    """
                    SELECT user_id
                    FROM user_credentials
                    WHERE username = ? COLLATE NOCASE
                    """,
                    (username,)
                ).fetchone()

                if credentials is None:
                    return None

                user_id = credentials["user_id"]

                if self._is_recovery_locked(
                    connection,
                    user_id,
                    now
                ):
                    return None

                stored_questions = connection.execute(
                    """
                    SELECT
                        question_key,
                        answer_hash,
                        answer_salt
                    FROM user_security_questions
                    WHERE user_id = ?
                    ORDER BY question_number
                    """,
                    (user_id,)
                ).fetchall()

                if len(stored_questions) != 3:

                    self._record_failed_recovery_attempt(
                        connection,
                        user_id,
                        now
                    )

                    return None

                stored_keys = {
                    row["question_key"]
                    for row in stored_questions
                }

                if set(normalized_answers.keys()) != stored_keys:

                    self._record_failed_recovery_attempt(
                        connection,
                        user_id,
                        now
                    )

                    return None

                correct_answers = 0

                for row in stored_questions:

                    question_key = row["question_key"]

                    is_correct = self._verify_hash(
                        normalized_answers[question_key],
                        row["answer_hash"],
                        row["answer_salt"]
                    )

                    if is_correct:
                        correct_answers += 1

                if correct_answers < 2:

                    self._record_failed_recovery_attempt(
                        connection,
                        user_id,
                        now
                    )

                    return None

                verified_user_id = user_id

                # Successful verification clears previous failures.
                connection.execute(
                    """
                    DELETE FROM password_recovery_attempts
                    WHERE user_id = ?
                    """,
                    (user_id,)
                )

            recovery_token = secrets.token_urlsafe(32)

            token_hash = hashlib.sha256(
                recovery_token.encode("utf-8")
            ).hexdigest()

            expires_at = (
                now + timedelta(
                    minutes=self.RECOVERY_TOKEN_MINUTES
                )
            )

            recovery_key = username.casefold()

            # A new verification invalidates any previous token
            # for the same username.
            self._verified_recoveries[recovery_key] = {
                "user_id": verified_user_id,
                "token_hash": token_hash,
                "expires_at": expires_at
            }

            return recovery_token

        finally:
            connection.close()

    # --------------------------------------------------
    # PASSWORD RECOVERY: RESET PASSWORD
    # --------------------------------------------------

    def reset_password(
        self,
        username,
        recovery_token,
        new_password
    ):
        """Reset a password using a verified, single-use token."""

        if not isinstance(username, str):
            return False

        username = username.strip()

        if not (
            self.MIN_USERNAME_LENGTH
            <= len(username)
            <= self.MAX_USERNAME_LENGTH
        ):
            return False

        self._validate_password(new_password)

        # Security answers cannot be submitted directly here.
        # A valid token from verify_security_answers is mandatory.
        if not isinstance(recovery_token, str) or not recovery_token:
            return False

        recovery_key = username.casefold()

        recovery_record = self._verified_recoveries.get(
            recovery_key
        )

        if recovery_record is None:
            return False

        now = self._current_utc_time()

        if now >= recovery_record["expires_at"]:
            self._verified_recoveries.pop(recovery_key, None)
            return False

        supplied_token_hash = hashlib.sha256(
            recovery_token.encode("utf-8")
        ).hexdigest()

        if not hmac.compare_digest(
            supplied_token_hash,
            recovery_record["token_hash"]
        ):
            return False

        user_id = recovery_record["user_id"]

        connection = self.database.get_connection()

        try:

            with connection:

                connection.execute("BEGIN IMMEDIATE")

                credentials = connection.execute(
                    """
                    SELECT
                        user_id,
                        password_hash,
                        password_salt
                    FROM user_credentials
                    WHERE username = ? COLLATE NOCASE
                    """,
                    (username,)
                ).fetchone()

                if (
                    credentials is None
                    or credentials["user_id"] != user_id
                ):
                    return False

                # Reject reuse of the existing password.
                if self._verify_password(
                    new_password,
                    credentials["password_hash"],
                    credentials["password_salt"]
                ):
                    raise ValueError(
                        "Your new password must be different "
                        "from your current password."
                    )

                password_salt = secrets.token_bytes(
                    self.SALT_BYTES
                )

                password_hash = self._hash_password(
                    new_password,
                    password_salt
                )

                cursor = connection.execute(
                    """
                    UPDATE user_credentials
                    SET password_hash = ?,
                        password_salt = ?
                    WHERE user_id = ?
                    """,
                    (
                        password_hash,
                        password_salt.hex(),
                        user_id
                    )
                )

                if cursor.rowcount != 1:
                    return False

                connection.execute(
                    """
                    DELETE FROM password_recovery_attempts
                    WHERE user_id = ?
                    """,
                    (user_id,)
                )

            # Consume the token only after a successful commit.
            self._verified_recoveries.pop(recovery_key, None)

            return True

        finally:
            connection.close()

    # --------------------------------------------------
    # CHANGE PASSWORD
    # --------------------------------------------------

    def change_password(
        self,
        user_id,
        current_password,
        new_password
    ):
        """Change a password after verifying session ownership."""

        self._authorize_account_access(user_id)

        self._validate_password(current_password)
        self._validate_password(new_password)

        connection = self.database.get_connection()

        try:

            with connection:

                credentials = connection.execute(
                    """
                    SELECT password_hash, password_salt
                    FROM user_credentials
                    WHERE user_id = ?
                    """,
                    (user_id,)
                ).fetchone()

                if credentials is None:
                    raise ValueError(
                        "This account has no login credentials."
                    )

                if not self._verify_password(
                    current_password,
                    credentials["password_hash"],
                    credentials["password_salt"]
                ):
                    raise ValueError(
                        "Current password is incorrect."
                    )

                # Reject reuse of the current password.
                if self._verify_password(
                    new_password,
                    credentials["password_hash"],
                    credentials["password_salt"]
                ):
                    raise ValueError(
                        "Your new password must be different "
                        "from your current password."
                    )

                password_salt = secrets.token_bytes(
                    self.SALT_BYTES
                )

                password_hash = self._hash_password(
                    new_password,
                    password_salt
                )

                connection.execute(
                    """
                    UPDATE user_credentials
                    SET password_hash = ?,
                        password_salt = ?
                    WHERE user_id = ?
                    """,
                    (
                        password_hash,
                        password_salt.hex(),
                        user_id
                    )
                )

            return True

        finally:
            connection.close()

    # --------------------------------------------------
    # ACCOUNT DELETION
    # --------------------------------------------------

    def delete_account(self, user_id, password):
        """Permanently delete an account after password verification."""

        self._authorize_account_access(user_id)
        self._validate_password(password)

        connection = self.database.get_connection()

        try:

            with connection:

                profile = connection.execute(
                    """
                    SELECT user_id
                    FROM user_profiles
                    WHERE user_id = ?
                    """,
                    (user_id,)
                ).fetchone()

                if profile is None:
                    raise ValueError(
                        "User account does not exist."
                    )

                credentials = connection.execute(
                    """
                    SELECT password_hash, password_salt
                    FROM user_credentials
                    WHERE user_id = ?
                    """,
                    (user_id,)
                ).fetchone()

                if credentials is None:
                    raise ValueError(
                        "This account has no login credentials."
                    )

                if not self._verify_password(
                    password,
                    credentials["password_hash"],
                    credentials["password_salt"]
                ):
                    raise ValueError("Incorrect password.")

                connection.execute(
                    """
                    DELETE FROM meal_logs
                    WHERE user_id = ?
                    """,
                    (user_id,)
                )

                connection.execute(
                    """
                    DELETE FROM recommendations
                    WHERE user_id = ?
                    """,
                    (user_id,)
                )

                connection.execute(
                    """
                    DELETE FROM user_profiles
                    WHERE user_id = ?
                    """,
                    (user_id,)
                )

            # Remove any outstanding recovery token for this account.
            for recovery_key, recovery in list(
                self._verified_recoveries.items()
            ):
                if recovery["user_id"] == user_id:
                    self._verified_recoveries.pop(
                        recovery_key,
                        None
                    )

            # A deleted account must not remain authenticated in memory.
            if self.session_manager is not None:
                if (
                    self.session_manager.is_authenticated()
                    and self.session_manager.get_current_user_id() == user_id
                ):
                    self.session_manager.logout()

            return True

        finally:
            connection.close()
