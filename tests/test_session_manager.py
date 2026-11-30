import unittest

from src.nutrition_expert.core.session_manager import SessionManager


class TestSessionManager(unittest.TestCase):

    def setUp(self):
        self.session = SessionManager()

        self.profile = {
            "user_id": 195,
            "name": "Huzaifa",
            "age": 21,
            "sex": "male"
        }

    def test_new_session_is_not_authenticated(self):
        self.assertFalse(self.session.is_authenticated())
        self.assertIsNone(self.session.get_current_user())

    def test_login_starts_session(self):
        result = self.session.login(self.profile)

        self.assertTrue(result)
        self.assertTrue(self.session.is_authenticated())
        self.assertEqual(self.session.get_current_user_id(), 195)

    def test_current_user_is_returned(self):
        self.session.login(self.profile)

        current_user = self.session.get_current_user()

        self.assertEqual(current_user["user_id"], 195)
        self.assertEqual(current_user["name"], "Huzaifa")

    def test_returned_profile_cannot_modify_session(self):
        self.session.login(self.profile)

        current_user = self.session.get_current_user()
        current_user["name"] = "Changed Name"

        self.assertEqual(
            self.session.get_current_user()["name"],
            "Huzaifa"
        )

    def test_login_rejects_second_active_user(self):
        self.session.login(self.profile)

        another_profile = {
            "user_id": 196,
            "name": "Another User"
        }

        with self.assertRaises(RuntimeError):
            self.session.login(another_profile)

        self.assertEqual(self.session.get_current_user_id(), 195)

    def test_logout_clears_session(self):
        self.session.login(self.profile)

        result = self.session.logout()

        self.assertTrue(result)
        self.assertFalse(self.session.is_authenticated())
        self.assertIsNone(self.session.get_current_user())

    def test_user_id_requires_authentication(self):
        with self.assertRaises(RuntimeError):
            self.session.get_current_user_id()

    def test_require_authenticated_user(self):
        self.session.login(self.profile)

        self.assertEqual(
            self.session.require_authenticated_user(),
            195
        )

    def test_invalid_profile_rejected(self):
        with self.assertRaises(ValueError):
            self.session.login(None)

    def test_invalid_user_id_rejected(self):
        invalid_profiles = [
            {"user_id": 0},
            {"user_id": -1},
            {"user_id": "195"},
            {"user_id": True},
            {}
        ]

        for profile in invalid_profiles:
            with self.subTest(profile=profile):
                with self.assertRaises(ValueError):
                    self.session.login(profile)

    # --------------------------------------------------
    # Authorization tests
    # --------------------------------------------------

    def test_authorize_current_user(self):
        self.session.login(self.profile)

        authorized_id = self.session.authorize_user(195)

        self.assertEqual(authorized_id, 195)

    def test_authorize_another_user_rejected(self):
        self.session.login(self.profile)

        with self.assertRaises(PermissionError):
            self.session.authorize_user(196)

        self.assertEqual(self.session.get_current_user_id(), 195)

    def test_authorization_requires_login(self):
        with self.assertRaises(RuntimeError):
            self.session.authorize_user(195)

    def test_authorization_rejects_invalid_ids(self):
        self.session.login(self.profile)

        invalid_ids = [
            0,
            -1,
            "195",
            True,
            False,
            None,
            195.0,
        ]

        for user_id in invalid_ids:
            with self.subTest(user_id=user_id):
                with self.assertRaises(ValueError):
                    self.session.authorize_user(user_id)

    def test_authorization_works_after_account_switch(self):
        self.session.login(self.profile)

        with self.assertRaises(PermissionError):
            self.session.authorize_user(196)

        self.session.logout()

        another_profile = {
            "user_id": 196,
            "name": "Another User"
        }

        self.session.login(another_profile)

        self.assertEqual(
            self.session.authorize_user(196),
            196
        )

        with self.assertRaises(PermissionError):
            self.session.authorize_user(195)


if __name__ == "__main__":
    unittest.main(verbosity=2)