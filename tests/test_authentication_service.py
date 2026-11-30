
import sqlite3
import tempfile
import unittest

from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.services.authentication_service import (
    AuthenticationService
)


class TestAuthenticationService(unittest.TestCase):

    def setUp(self):

        self.original_hash_iterations = (
            AuthenticationService.HASH_ITERATIONS
        )

        # Keep tests fast without weakening production security.
        AuthenticationService.HASH_ITERATIONS = 1000

        self.temp_directory = tempfile.TemporaryDirectory()

        database_path = (
            Path(self.temp_directory.name) / "test_nutrition.db"
        )

        self.database = DatabaseManager(database_path)
        self.database.initialize_database()

        self.session_manager = SessionManager()

        self.authentication = AuthenticationService(
            database_manager=self.database,
            session_manager=self.session_manager
        )

        self.password = "SecurePass123"

        self.security_answers = {
            "first_school": "My First School",
            "first_pet": "Tommy",
            "birth_city": "Peshawar"
        }

        self.registration_counter = 0

        self.user_id = self.register_test_account(
            name="Huzaifa",
            username="zaif",
            password=self.password
        )

        self.login_user("zaif", self.password)

    def tearDown(self):

        self.session_manager.logout()
        self.temp_directory.cleanup()

        AuthenticationService.HASH_ITERATIONS = (
            self.original_hash_iterations
        )

    # --------------------------------------------------
    # TEST HELPERS
    # --------------------------------------------------

    def register_test_account(self, **overrides):

        self.registration_counter += 1

        profile_data = {
            "name": "New User",
            "age": 22,
            "sex": "male",
            "height_cm": 175,
            "weight_kg": 70,
            "activity_level": "moderate",
            "goal": "maintenance",
            "password": "Registration123",
            "username": f"testuser{self.registration_counter}",
            "security_answers": self.security_answers.copy()
        }

        profile_data.update(overrides)

        return self.authentication.create_account(
            **profile_data
        )

    def login_user(self, username, password):

        profile = self.authentication.authenticate(
            username,
            password
        )

        self.assertIsNotNone(profile)

        return self.session_manager.login(profile)

    def create_second_user(self, name="Second User"):

        return self.register_test_account(
            name=name,
            username="seconduser",
            password="SecondPassword123"
        )

    def assert_password_is_hashed(self, user_id, password):

        connection = self.database.get_connection()

        try:

            credentials = connection.execute(
                """
                SELECT password_hash, password_salt
                FROM user_credentials
                WHERE user_id = ?
                """,
                (user_id,)
            ).fetchone()

            self.assertIsNotNone(credentials)

            self.assertNotEqual(
                credentials["password_hash"],
                password
            )

            self.assertNotEqual(
                credentials["password_salt"],
                password
            )

            self.assertEqual(
                len(bytes.fromhex(credentials["password_hash"])),
                AuthenticationService.HASH_BYTES
            )

            self.assertEqual(
                len(bytes.fromhex(credentials["password_salt"])),
                AuthenticationService.SALT_BYTES
            )

        finally:
            connection.close()

    def get_recovery_attempts(self, user_id):

        connection = self.database.get_connection()

        try:

            return connection.execute(
                """
                SELECT failed_attempts, locked_until
                FROM password_recovery_attempts
                WHERE user_id = ?
                """,
                (user_id,)
            ).fetchone()

        finally:
            connection.close()

    def wrong_security_answers(self):

        return {
            "first_school": "Incorrect School",
            "first_pet": "Incorrect Pet",
            "birth_city": "Incorrect City"
        }

    def verify_valid_answers(self, username="zaif", answers=None):

        if answers is None:
            answers = self.security_answers

        token = self.authentication.verify_security_answers(
            username,
            answers
        )

        self.assertIsNotNone(token)
        self.assertIsInstance(token, str)

        return token

    def recover_password(
        self,
        new_password="RecoveredPass123",
        username="zaif",
        answers=None
    ):

        token = self.verify_valid_answers(
            username=username,
            answers=answers
        )

        return self.authentication.reset_password(
            username,
            token,
            new_password
        )

    # --------------------------------------------------
    # ACCOUNT REGISTRATION TESTS
    # --------------------------------------------------

    def test_account_registration_successful(self):

        new_user_id = self.register_test_account()

        self.assertIsInstance(new_user_id, int)
        self.assertGreater(new_user_id, 0)

    def test_registration_creates_credentials(self):

        new_user_id = self.register_test_account()

        self.assertTrue(
            self.authentication.has_credentials(new_user_id)
        )

    def test_registration_creates_three_security_questions(self):

        new_user_id = self.register_test_account()

        connection = self.database.get_connection()

        try:

            questions = connection.execute(
                """
                SELECT question_number, question_key
                FROM user_security_questions
                WHERE user_id = ?
                ORDER BY question_number
                """,
                (new_user_id,)
            ).fetchall()

            self.assertEqual(len(questions), 3)

            self.assertEqual(
                [row["question_number"] for row in questions],
                [1, 2, 3]
            )

            self.assertEqual(
                {row["question_key"] for row in questions},
                set(self.security_answers.keys())
            )

        finally:
            connection.close()

    def test_security_answers_are_not_stored_as_plain_text(self):

        new_user_id = self.register_test_account()

        connection = self.database.get_connection()

        try:

            rows = connection.execute(
                """
                SELECT answer_hash, answer_salt
                FROM user_security_questions
                WHERE user_id = ?
                """,
                (new_user_id,)
            ).fetchall()

            self.assertEqual(len(rows), 3)

            for row in rows:

                self.assertNotIn(
                    row["answer_hash"],
                    self.security_answers.values()
                )

                self.assertEqual(
                    len(bytes.fromhex(row["answer_hash"])),
                    AuthenticationService.HASH_BYTES
                )

                self.assertEqual(
                    len(bytes.fromhex(row["answer_salt"])),
                    AuthenticationService.SALT_BYTES
                )

        finally:
            connection.close()

    def test_registration_allows_immediate_username_login(self):

        new_user_id = self.register_test_account(
            username="immediatelogin"
        )

        result = self.authentication.authenticate(
            "immediatelogin",
            "Registration123"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["user_id"], new_user_id)
        self.assertEqual(result["name"], "New User")

    def test_registration_normalizes_username(self):

        new_user_id = self.register_test_account(
            username="  MyUser123  "
        )

        result = self.authentication.authenticate(
            "myuser123",
            "Registration123"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["user_id"], new_user_id)

    def test_duplicate_username_rejected_case_insensitively(self):

        with self.assertRaises(ValueError):

            self.register_test_account(
                username="ZAIF"
            )

    def test_registration_rejects_invalid_username(self):

        invalid_usernames = [
            "ab",
            "username with spaces",
            "user@name",
            "user-name",
            "a" * 31,
            ""
        ]

        for username in invalid_usernames:

            with self.subTest(username=username):

                with self.assertRaises(ValueError):

                    self.register_test_account(
                        username=username
                    )

    def test_registration_rejects_invalid_profile(self):

        with self.assertRaises(ValueError):

            self.register_test_account(age=17)

    def test_registration_rejects_invalid_password(self):

        with self.assertRaises(ValueError):

            self.register_test_account(password="short")

    def test_registration_requires_exactly_three_questions(self):

        invalid_answers = {
            "first_school": "School",
            "first_pet": "Tommy"
        }

        with self.assertRaises(ValueError):

            self.register_test_account(
                security_answers=invalid_answers
            )

    def test_registration_rejects_duplicate_questions(self):

        invalid_answers = {
            "first_school": "School",
            "first_pet": "Tommy",
            "first_school_duplicate": "Peshawar"
        }

        with self.assertRaises(ValueError):

            self.register_test_account(
                security_answers=invalid_answers
            )

    def test_registration_rejects_unknown_question(self):

        invalid_answers = {
            "first_school": "School",
            "first_pet": "Tommy",
            "unknown_question": "Answer"
        }

        with self.assertRaises(ValueError):

            self.register_test_account(
                security_answers=invalid_answers
            )

    def test_registration_rejects_empty_security_answer(self):

        invalid_answers = {
            "first_school": "School",
            "first_pet": "   ",
            "birth_city": "Peshawar"
        }

        with self.assertRaises(ValueError):

            self.register_test_account(
                security_answers=invalid_answers
            )

    def test_registration_rolls_back_if_credentials_fail(self):

        connection = self.database.get_connection()

        try:

            connection.execute(
                """
                CREATE TRIGGER fail_credentials_insert
                BEFORE INSERT ON user_credentials
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Simulated credential insertion failure'
                    );
                END;
                """
            )

        finally:
            connection.close()

        with self.assertRaises(sqlite3.IntegrityError):

            self.register_test_account(
                username="rollbackuser"
            )

        connection = self.database.get_connection()

        try:

            profile_count = connection.execute(
                """
                SELECT COUNT(*)
                FROM user_profiles
                WHERE name = 'New User'
                """
            ).fetchone()[0]

            credential_count = connection.execute(
                """
                SELECT COUNT(*)
                FROM user_credentials
                """
            ).fetchone()[0]

            question_count = connection.execute(
                """
                SELECT COUNT(*)
                FROM user_security_questions
                """
            ).fetchone()[0]

            self.assertEqual(profile_count, 0)
            self.assertEqual(credential_count, 1)
            self.assertEqual(question_count, 3)

        finally:
            connection.close()

    # --------------------------------------------------
    # AUTHENTICATION TESTS
    # --------------------------------------------------

    def test_login_using_username(self):

        result = self.authentication.authenticate(
            "zaif",
            self.password
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["user_id"], self.user_id)
        self.assertEqual(result["name"], "Huzaifa")

        self.assertNotIn("password_hash", result)
        self.assertNotIn("password_salt", result)

    def test_login_username_is_case_insensitive(self):

        result = self.authentication.authenticate(
            "ZAIF",
            self.password
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["user_id"], self.user_id)

    def test_login_rejects_profile_name(self):

        result = self.authentication.authenticate(
            "Huzaifa",
            self.password
        )

        self.assertIsNone(result)

    def test_login_rejects_numeric_user_id(self):

        result = self.authentication.authenticate(
            str(self.user_id),
            self.password
        )

        self.assertIsNone(result)

    def test_incorrect_password_rejected(self):

        result = self.authentication.authenticate(
            "zaif",
            "WrongPassword123"
        )

        self.assertIsNone(result)

    def test_unknown_username_rejected(self):

        result = self.authentication.authenticate(
            "unknownuser",
            self.password
        )

        self.assertIsNone(result)

    def test_password_is_not_stored_as_plain_text(self):

        self.assert_password_is_hashed(
            self.user_id,
            self.password
        )

    def test_invalid_login_username_rejected(self):

        self.assertIsNone(
            self.authentication.authenticate(
                "",
                self.password
            )
        )

    def test_invalid_login_password_length_rejected(self):

        self.assertIsNone(
            self.authentication.authenticate(
                "zaif",
                "short"
            )
        )

    # --------------------------------------------------
    # SECURITY QUESTION RETRIEVAL TESTS
    # --------------------------------------------------

    def test_get_security_questions_successful(self):

        questions = self.authentication.get_security_questions(
            "zaif"
        )

        self.assertEqual(len(questions), 3)

        returned_keys = {
            question["question_key"]
            for question in questions
        }

        self.assertEqual(
            returned_keys,
            set(self.security_answers.keys())
        )

        for question in questions:

            self.assertIn("question_text", question)

            self.assertTrue(
                question["question_text"]
            )

    def test_security_questions_are_case_insensitive_by_username(self):

        questions = self.authentication.get_security_questions(
            "ZAIF"
        )

        self.assertEqual(len(questions), 3)

    def test_unknown_username_returns_no_security_questions(self):

        questions = self.authentication.get_security_questions(
            "unknownuser"
        )

        self.assertEqual(questions, [])

    # --------------------------------------------------
    # PASSWORD RECOVERY TESTS
    # --------------------------------------------------

    def test_password_recovery_with_three_correct_answers(self):

        result = self.recover_password()

        self.assertTrue(result)

        self.assertIsNone(
            self.authentication.authenticate(
                "zaif",
                self.password
            )
        )

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                "RecoveredPass123"
            )
        )

    def test_password_recovery_with_two_correct_answers(self):

        answers = {
            "first_school": "My First School",
            "first_pet": "Tommy",
            "birth_city": "Wrong City"
        }

        result = self.recover_password(answers=answers)

        self.assertTrue(result)

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                "RecoveredPass123"
            )
        )

    def test_password_recovery_with_one_correct_answer_fails(self):

        answers = {
            "first_school": "My First School",
            "first_pet": "Wrong Pet",
            "birth_city": "Wrong City"
        }

        token = self.authentication.verify_security_answers(
            "zaif",
            answers
        )

        self.assertIsNone(token)

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                self.password
            )
        )

    def test_password_recovery_with_no_correct_answers_fails(self):

        token = self.authentication.verify_security_answers(
            "zaif",
            self.wrong_security_answers()
        )

        self.assertIsNone(token)

    def test_password_recovery_normalizes_answers(self):

        answers = {
            "first_school": "  MY   FIRST SCHOOL ",
            "first_pet": " TOMMY ",
            "birth_city": "PESHAWAR"
        }

        result = self.recover_password(answers=answers)

        self.assertTrue(result)

    def test_password_recovery_rejects_wrong_question_keys(self):

        answers = {
            "first_school": "My First School",
            "first_pet": "Tommy",
            "favorite_teacher": "Teacher"
        }

        token = self.authentication.verify_security_answers(
            "zaif",
            answers
        )

        self.assertIsNone(token)

    def test_password_recovery_rejects_unknown_username(self):

        token = self.authentication.verify_security_answers(
            "unknownuser",
            self.security_answers
        )

        self.assertIsNone(token)

    def test_password_recovery_rejects_invalid_new_password(self):

        token = self.verify_valid_answers()

        with self.assertRaises(ValueError):

            self.authentication.reset_password(
                "zaif",
                token,
                "short"
            )

        # Invalid password must not consume the valid token.
        result = self.authentication.reset_password(
            "zaif",
            token,
            "RecoveredPass123"
        )

        self.assertTrue(result)

    def test_failed_recovery_attempts_are_persisted(self):

        token = self.authentication.verify_security_answers(
            "zaif",
            self.wrong_security_answers()
        )

        self.assertIsNone(token)

        attempts = self.get_recovery_attempts(
            self.user_id
        )

        self.assertIsNotNone(attempts)
        self.assertEqual(attempts["failed_attempts"], 1)
        self.assertIsNone(attempts["locked_until"])

    def test_five_failed_attempts_lock_recovery(self):

        for _ in range(5):

            token = self.authentication.verify_security_answers(
                "zaif",
                self.wrong_security_answers()
            )

            self.assertIsNone(token)

        attempts = self.get_recovery_attempts(
            self.user_id
        )

        self.assertIsNotNone(attempts)
        self.assertEqual(attempts["failed_attempts"], 5)
        self.assertIsNotNone(attempts["locked_until"])

        # Correct answers must not bypass an active lockout.
        token = self.authentication.verify_security_answers(
            "zaif",
            self.security_answers
        )

        self.assertIsNone(token)

    def test_recovery_lockout_survives_service_restart(self):

        for _ in range(5):

            self.authentication.verify_security_answers(
                "zaif",
                self.wrong_security_answers()
            )

        new_authentication_service = AuthenticationService(
            database_manager=self.database,
            session_manager=self.session_manager
        )

        token = new_authentication_service.verify_security_answers(
            "zaif",
            self.security_answers
        )

        self.assertIsNone(token)

    def test_successful_recovery_clears_failed_attempts(self):

        self.authentication.verify_security_answers(
            "zaif",
            self.wrong_security_answers()
        )

        self.assertIsNotNone(
            self.get_recovery_attempts(self.user_id)
        )

        token = self.authentication.verify_security_answers(
            "zaif",
            self.security_answers
        )

        self.assertIsNotNone(token)

        self.assertIsNone(
            self.get_recovery_attempts(self.user_id)
        )

        result = self.authentication.reset_password(
            "zaif",
            token,
            "RecoveredPass123"
        )

        self.assertTrue(result)

    def test_reset_password_rejects_answers_dictionary(self):

        result = self.authentication.reset_password(
            "zaif",
            self.security_answers,
            "RecoveredPass123"
        )

        self.assertFalse(result)

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                self.password
            )
        )

    def test_reset_password_rejects_forged_token(self):

        result = self.authentication.reset_password(
            "zaif",
            "forged-recovery-token",
            "RecoveredPass123"
        )

        self.assertFalse(result)

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                self.password
            )
        )

    def test_invalid_token_does_not_consume_valid_token(self):

        token = self.verify_valid_answers()

        invalid_result = self.authentication.reset_password(
            "zaif",
            "incorrect-token",
            "RecoveredPass123"
        )

        self.assertFalse(invalid_result)

        valid_result = self.authentication.reset_password(
            "zaif",
            token,
            "RecoveredPass123"
        )

        self.assertTrue(valid_result)

    def test_expired_recovery_token_is_rejected(self):

        token = self.verify_valid_answers()

        recovery = self.authentication._verified_recoveries[
            "zaif"
        ]

        recovery["expires_at"] = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        )

        result = self.authentication.reset_password(
            "zaif",
            token,
            "RecoveredPass123"
        )

        self.assertFalse(result)

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                self.password
            )
        )

    def test_recovery_token_cannot_be_reused(self):

        token = self.verify_valid_answers()

        first_result = self.authentication.reset_password(
            "zaif",
            token,
            "RecoveredPass123"
        )

        self.assertTrue(first_result)

        second_result = self.authentication.reset_password(
            "zaif",
            token,
            "AnotherSecurePass123"
        )

        self.assertFalse(second_result)

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                "RecoveredPass123"
            )
        )

        self.assertIsNone(
            self.authentication.authenticate(
                "zaif",
                "AnotherSecurePass123"
            )
        )

    def test_new_verification_invalidates_previous_token(self):

        first_token = self.verify_valid_answers()

        second_token = self.verify_valid_answers()

        self.assertNotEqual(first_token, second_token)

        old_token_result = self.authentication.reset_password(
            "zaif",
            first_token,
            "RecoveredPass123"
        )

        self.assertFalse(old_token_result)

        new_token_result = self.authentication.reset_password(
            "zaif",
            second_token,
            "RecoveredPass123"
        )

        self.assertTrue(new_token_result)

    def test_password_recovery_rejects_current_password(self):

        token = self.verify_valid_answers()

        with self.assertRaises(ValueError):

            self.authentication.reset_password(
                "zaif",
                token,
                self.password
            )

        # The old password must still work.
        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                self.password
            )
        )

        # The failed attempt must not consume the recovery token.
        result = self.authentication.reset_password(
            "zaif",
            token,
            "DifferentSecurePass123"
        )

        self.assertTrue(result)

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                "DifferentSecurePass123"
            )
        )

    # --------------------------------------------------
    # PASSWORD CHANGE TESTS
    # --------------------------------------------------

    def test_password_change_successful(self):

        result = self.authentication.change_password(
            self.user_id,
            self.password,
            "NewSecurePass123"
        )

        self.assertTrue(result)

        old_login = self.authentication.authenticate(
            "zaif",
            self.password
        )

        new_login = self.authentication.authenticate(
            "zaif",
            "NewSecurePass123"
        )

        self.assertIsNone(old_login)
        self.assertIsNotNone(new_login)

    def test_password_change_rejects_reusing_current_password(self):

        with self.assertRaises(ValueError):

            self.authentication.change_password(
                self.user_id,
                self.password,
                self.password
            )

        self.assertIsNotNone(
            self.authentication.authenticate(
                "zaif",
                self.password
            )
        )

    def test_wrong_current_password_rejected(self):

        with self.assertRaises(ValueError):

            self.authentication.change_password(
                self.user_id,
                "WrongPassword123",
                "NewSecurePass123"
            )

    def test_password_change_requires_authenticated_session(self):

        self.session_manager.logout()

        with self.assertRaises(RuntimeError):

            self.authentication.change_password(
                self.user_id,
                self.password,
                "NewSecurePass123"
            )

    def test_user_cannot_change_another_users_password(self):

        second_user_id = self.create_second_user()

        with self.assertRaises(PermissionError):

            self.authentication.change_password(
                second_user_id,
                "SecondPassword123",
                "ChangedPassword123"
            )

        second_user = self.authentication.authenticate(
            "seconduser",
            "SecondPassword123"
        )

        self.assertIsNotNone(second_user)

    def test_password_change_rejects_invalid_new_password(self):

        with self.assertRaises(ValueError):

            self.authentication.change_password(
                self.user_id,
                self.password,
                "short"
            )

    def test_password_change_rejects_invalid_user_id(self):

        with self.assertRaises(ValueError):

            self.authentication.change_password(
                -1,
                self.password,
                "NewSecurePass123"
            )

    # --------------------------------------------------
    # ACCOUNT DELETION TESTS
    # --------------------------------------------------

    def test_account_deletion_successful(self):

        result = self.authentication.delete_account(
            self.user_id,
            self.password
        )

        self.assertTrue(result)

        connection = self.database.get_connection()

        try:

            profile = connection.execute(
                """
                SELECT 1
                FROM user_profiles
                WHERE user_id = ?
                """,
                (self.user_id,)
            ).fetchone()

            credentials = connection.execute(
                """
                SELECT 1
                FROM user_credentials
                WHERE user_id = ?
                """,
                (self.user_id,)
            ).fetchone()

            questions = connection.execute(
                """
                SELECT 1
                FROM user_security_questions
                WHERE user_id = ?
                """,
                (self.user_id,)
            ).fetchone()

            self.assertIsNone(profile)
            self.assertIsNone(credentials)
            self.assertIsNone(questions)

        finally:
            connection.close()

    def test_account_deletion_removes_recovery_attempts(self):

        self.authentication.verify_security_answers(
            "zaif",
            self.wrong_security_answers()
        )

        self.assertIsNotNone(
            self.get_recovery_attempts(self.user_id)
        )

        self.authentication.delete_account(
            self.user_id,
            self.password
        )

        self.assertIsNone(
            self.get_recovery_attempts(self.user_id)
        )

    def test_account_deletion_rejects_wrong_password(self):

        with self.assertRaises(ValueError):

            self.authentication.delete_account(
                self.user_id,
                "WrongPassword123"
            )

        self.assertTrue(
            self.authentication.has_credentials(self.user_id)
        )

    def test_account_deletion_requires_authenticated_session(self):

        self.session_manager.logout()

        with self.assertRaises(RuntimeError):

            self.authentication.delete_account(
                self.user_id,
                self.password
            )

        self.assertTrue(
            self.authentication.has_credentials(self.user_id)
        )

    def test_user_cannot_delete_another_users_account(self):

        second_user_id = self.create_second_user()

        with self.assertRaises(PermissionError):

            self.authentication.delete_account(
                second_user_id,
                "SecondPassword123"
            )

        self.assertTrue(
            self.authentication.has_credentials(second_user_id)
        )

    def test_account_deletion_does_not_affect_other_users(self):

        second_user_id = self.create_second_user()

        self.authentication.delete_account(
            self.user_id,
            self.password
        )

        self.assertFalse(
            self.authentication.has_credentials(self.user_id)
        )

        self.assertTrue(
            self.authentication.has_credentials(second_user_id)
        )

        second_user = self.authentication.authenticate(
            "seconduser",
            "SecondPassword123"
        )

        self.assertIsNotNone(second_user)
        self.assertEqual(second_user["name"], "Second User")

    def test_account_deletion_rolls_back_on_database_failure(self):

        connection = self.database.get_connection()

        try:

            connection.execute(
                """
                CREATE TRIGGER fail_profile_deletion
                BEFORE DELETE ON user_profiles
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Simulated profile deletion failure'
                    );
                END;
                """
            )

        finally:
            connection.close()

        with self.assertRaises(sqlite3.IntegrityError):

            self.authentication.delete_account(
                self.user_id,
                self.password
            )

        self.assertTrue(
            self.authentication.has_credentials(self.user_id)
        )

        connection = self.database.get_connection()

        try:

            profile = connection.execute(
                """
                SELECT 1
                FROM user_profiles
                WHERE user_id = ?
                """,
                (self.user_id,)
            ).fetchone()

            self.assertIsNotNone(profile)

        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
