
import os
import tempfile
import unittest

from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QMainWindow

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.authentication_service import (
    AuthenticationService,
)
from src.nutrition_expert.ui.dashboard_page import DashboardPage
from src.nutrition_expert.ui.food_database_page import FoodDatabasePage
from src.nutrition_expert.ui.meal_tracking_page import MealTrackingPage
from src.nutrition_expert.ui.recommendations_page import RecommendationsPage
from src.nutrition_expert.ui.notifications import NotificationDialog
from src.nutrition_expert.ui.reports_page import ReportsPage
from src.nutrition_expert.ui.main_window import MainWindow
from src.nutrition_expert.ui.profile_page import DeleteAccountDialog
from src.nutrition_expert.ui.nutrition_insights_page import NutritionInsightsPage
from main import ApplicationController


class ObservedLoginWindow(QMainWindow):
    """Small real Qt window that records the state when Login is shown."""

    authenticated = Signal(dict)
    instances = []

    def __init__(self, authentication_service, session_manager, initial_page):
        super().__init__()
        self.session_manager = session_manager
        self.initial_page = initial_page
        self.session_was_authenticated_when_shown = None
        self.raised = False
        self.activated = False
        type(self).instances.append(self)

    def showEvent(self, event):
        self.session_was_authenticated_when_shown = (
            self.session_manager.is_authenticated()
        )
        super().showEvent(event)

    def raise_(self):
        self.raised = True

    def activateWindow(self):
        self.activated = True


class TestMainWindow(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.app = QApplication.instance()

        if cls.app is None:
            cls.app = QApplication([])

    def setUp(self):

        self.original_hash_iterations = (
            AuthenticationService.HASH_ITERATIONS
        )

        # Reduce hashing cost in tests without changing production security.
        AuthenticationService.HASH_ITERATIONS = 1000

        self.temp_directory = tempfile.TemporaryDirectory()

        database_path = (
            Path(self.temp_directory.name) / "test_nutrition.db"
        )

        self.database = DatabaseManager(database_path)
        self.database.initialize_database()

        self.session_manager = SessionManager()

        self.authentication_service = AuthenticationService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.user_id = self.authentication_service.create_account(
            name="GUI Test User",
            username="gui_test_user",
            age=22,
            sex="male",
            height_cm=175,
            weight_kg=70,
            activity_level="moderate",
            goal="maintenance",
            password="SecurePass123",
            security_answers={
                "first_school": "Test School",
                "first_pet": "Tommy",
                "birth_city": "Peshawar",
            },
        )

        profile = self.authentication_service.authenticate(
            "gui_test_user",
            "SecurePass123",
        )

        self.assertIsNotNone(profile)

        self.session_manager.login(profile)

        self.window = MainWindow(
            database_manager=self.database,
            session_manager=self.session_manager,
            authentication_service=self.authentication_service,
        )

        self.app.processEvents()

    def tearDown(self):

        if hasattr(self, "window") and self.window is not None:
            self.window.close()
            self.window.deleteLater()
            self.window = None

        self.session_manager.logout()

        self.app.processEvents()

        self.temp_directory.cleanup()

        AuthenticationService.HASH_ITERATIONS = (
            self.original_hash_iterations
        )

    # --------------------------------------------------
    # INITIALIZATION TESTS
    # --------------------------------------------------

    def test_main_window_initializes(self):

        self.assertIsNotNone(self.window)

        self.assertEqual(
            self.window.windowTitle(),
            "Nutrition Expert System",
        )

        self.assertTrue(
            self.session_manager.is_authenticated()
        )

    def test_account_menu_exposes_notification_sound_toggle(self):
        action = self.window.notification_sounds_action
        self.assertEqual(action.text(), "Notification Sounds")
        self.assertTrue(action.isCheckable())

    def test_all_nine_application_pages_are_registered(self):

        expected_pages = {
            "dashboard",
            "insights",
            "profiles",
            "foods",
            "meals",
            "meal_log",
            "planner",
            "recommendations",
            "reports",
        }

        self.assertEqual(
            set(self.window.page_indices.keys()),
            expected_pages,
        )

        self.assertEqual(
            self.window.pages.count(),
            9,
        )

    def test_dashboard_is_initial_page(self):

        self.assertEqual(
            self.window.pages.currentIndex(),
            self.window.page_indices["dashboard"],
        )

        self.assertEqual(
            self.window.page_title.text(),
            "Dashboard",
        )

    def test_insights_navigation_and_sidebar_have_two_states(self):
        self.window.navigation_buttons["insights"].click()
        self.app.processEvents()
        self.assertIsInstance(
            self.window.pages.currentWidget().widget(),
            NutritionInsightsPage,
        )
        self.assertEqual(self.window.page_title.text(), "Nutrition Insights")
        self.assertIs(
            self.window.sidebar_toggle_button.parentWidget(),
            self.window.sidebar,
        )
        self.assertEqual(self.window.sidebar_toggle_button.text(), "")
        self.assertFalse(self.window.sidebar_toggle_button.icon().isNull())
        self.assertEqual(
            self.window.sidebar_toggle_button.toolTip(),
            "Collapse navigation",
        )
        self.assertFalse(
            hasattr(self.window.dashboard_page, "sidebar_toggle_button")
        )

        self.window.sidebar_toggle_button.click()
        self.assertEqual(self.window.sidebar_mode, "collapsed")
        self.assertEqual(self.window.sidebar.width(), 78)
        self.assertEqual(self.window.sidebar_toggle_button.text(), "")
        self.assertEqual(
            self.window.sidebar_toggle_button.accessibleName(),
            "Navigation menu",
        )
        self.assertEqual(
            self.window.sidebar_toggle_button.toolTip(),
            "Expand navigation",
        )
        self.assertTrue(all(not button.text()
                            for button in self.window.navigation_buttons.values()))
        self.assertTrue(all(button.icon().isNull() is False
                            for button in self.window.navigation_buttons.values()))
        self.assertEqual(self.window.version_label.text(), "V1.0")
        self.window.navigation_buttons["reports"].click()
        self.assertEqual(self.window.sidebar_mode, "collapsed")
        self.assertTrue(all(not button.text()
                            for button in self.window.navigation_buttons.values()))
        self.window.sidebar_toggle_button.click()
        self.assertEqual(self.window.sidebar_mode, "expanded")
        self.assertEqual(self.window.sidebar.width(), 250)
        self.assertEqual(self.window.sidebar_toggle_button.text(), "")
        self.assertEqual(
            self.window.sidebar_toggle_button.toolTip(),
            "Collapse navigation",
        )
        self.assertTrue(all(button.text()
                            for button in self.window.navigation_buttons.values()))

    def test_sidebar_items_follow_requested_order(self):
        self.assertEqual(
            [
                self.window.navigation_buttons[page_id].text()
                for page_id in self.window.navigation_buttons
            ],
            [
                "Dashboard",
                "Daily Meal Log",
                "Meal Tracking",
                "Meal Planner",
                "Recommendations",
                "Food Database",
                "Nutrition Insights",
                "Reports & Analytics",
                "My Profile",
            ],
        )

    def test_delete_account_dialog_requires_acknowledgement_and_password(self):
        dialog = DeleteAccountDialog()

        self.assertFalse(dialog.delete_button.isEnabled())
        dialog.confirm_checkbox.setChecked(True)
        self.assertFalse(dialog.delete_button.isEnabled())
        dialog.password_input.setText("SecurePass123")
        self.assertTrue(dialog.delete_button.isEnabled())
        self.assertEqual(
            dialog.password_input.echoMode(),
            QLineEdit.EchoMode.Password,
        )

        dialog.reject()
        self.assertTrue(self.session_manager.is_authenticated())
        self.assertTrue(
            self.authentication_service.has_credentials(self.user_id)
        )

    def test_delete_account_cancel_leaves_account_unchanged(self):
        from unittest.mock import patch

        with patch.object(
            DeleteAccountDialog,
            "exec",
            return_value=QDialog.DialogCode.Rejected,
        ), patch.object(
            self.authentication_service,
            "delete_account",
        ) as delete_account:
            self.window.profile_page.delete_account()

        delete_account.assert_not_called()
        self.assertTrue(self.session_manager.is_authenticated())
        self.assertTrue(
            self.authentication_service.has_credentials(self.user_id)
        )

    def test_delete_account_wrong_password_reports_failure_and_preserves_session(self):
        from unittest.mock import patch
        from types import SimpleNamespace

        password_input = QLineEdit()
        password_input.setText("WrongPassword123")
        fake_dialog = SimpleNamespace(
            exec=lambda: QDialog.DialogCode.Accepted,
            password_input=password_input,
        )
        with patch(
            "src.nutrition_expert.ui.profile_page.DeleteAccountDialog",
            return_value=fake_dialog,
        ), patch.object(NotificationDialog, "error") as warning:
            self.window.profile_page.delete_account()

        warning.assert_called_once()
        self.assertTrue(self.session_manager.is_authenticated())
        self.assertTrue(
            self.authentication_service.has_credentials(self.user_id)
        )

    def test_delete_account_success_returns_to_unauthenticated_state(self):
        from unittest.mock import patch
        from types import SimpleNamespace

        password_input = QLineEdit()
        password_input.setText("SecurePass123")
        fake_dialog = SimpleNamespace(
            exec=lambda: QDialog.DialogCode.Accepted,
            password_input=password_input,
        )
        deleted_signal = []
        self.window.profile_page.account_deleted.connect(
            lambda: deleted_signal.append(True)
        )
        with patch(
            "src.nutrition_expert.ui.profile_page.DeleteAccountDialog",
            return_value=fake_dialog,
        ), patch.object(NotificationDialog, "success"):
            self.window.profile_page.delete_account()

        self.assertEqual(deleted_signal, [True])
        self.assertFalse(self.session_manager.is_authenticated())
        self.assertFalse(
            self.authentication_service.has_credentials(self.user_id)
        )

    def test_logout_shows_login_before_closing_main_window(self):
        from unittest.mock import patch

        ObservedLoginWindow.instances.clear()
        previous_quit_setting = self.app.quitOnLastWindowClosed()
        self.app.setQuitOnLastWindowClosed(True)
        controller = ApplicationController(
            database=self.database,
            session_manager=self.session_manager,
            authentication_service=self.authentication_service,
        )
        controller.main_window = self.window
        self.window.logout_requested.connect(controller.handle_logout)
        self.window.show()
        self.app.processEvents()
        original_close = self.window.close

        def close_after_login_is_ready():
            self.assertEqual(len(ObservedLoginWindow.instances), 1)
            login = ObservedLoginWindow.instances[0]
            self.assertTrue(login.isVisible())
            self.assertFalse(self.session_manager.is_authenticated())
            return original_close()

        try:
            with patch("main.AuthWindow", ObservedLoginWindow), patch.object(
                self.window,
                "close",
                side_effect=close_after_login_is_ready,
            ) as close_window, patch.object(
                self.session_manager,
                "logout",
                wraps=self.session_manager.logout,
            ) as logout:
                self.window.handle_logout()
                self.app.processEvents()

                self.assertEqual(len(ObservedLoginWindow.instances), 1)
                login = ObservedLoginWindow.instances[0]
                self.assertEqual(login.initial_page, "login")
                self.assertFalse(login.session_was_authenticated_when_shown)
                self.assertTrue(login.raised)
                self.assertTrue(login.activated)
                self.assertFalse(self.window.isVisible())
                self.assertIsNone(controller.main_window)
                close_window.assert_called_once()
                logout.assert_called_once()

                # A repeated or delayed logout request cannot create another
                # Login window or clear persisted session state again.
                self.window.logout_requested.emit()
                self.assertEqual(len(ObservedLoginWindow.instances), 1)
                logout.assert_called_once()
                login.close()
        finally:
            self.app.setQuitOnLastWindowClosed(previous_quit_setting)

    def test_successful_account_deletion_transitions_to_login_after_commit(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        ObservedLoginWindow.instances.clear()
        controller = ApplicationController(
            database=self.database,
            session_manager=self.session_manager,
            authentication_service=self.authentication_service,
        )
        controller.main_window = self.window
        self.window.logout_requested.connect(controller.handle_logout)
        self.window.show()
        password_input = QLineEdit()
        password_input.setText("SecurePass123")
        fake_dialog = SimpleNamespace(
            exec=lambda: QDialog.DialogCode.Accepted,
            password_input=password_input,
        )
        original_close = self.window.close

        def close_after_login_is_ready():
            self.assertEqual(len(ObservedLoginWindow.instances), 1)
            self.assertTrue(ObservedLoginWindow.instances[0].isVisible())
            self.assertFalse(self.session_manager.is_authenticated())
            return original_close()

        def verify_success_notice_follows_commit(*_args):
            self.assertFalse(
                self.authentication_service.has_credentials(self.user_id)
            )
            self.assertFalse(self.session_manager.is_authenticated())

        with patch(
            "src.nutrition_expert.ui.profile_page.DeleteAccountDialog",
            return_value=fake_dialog,
        ), patch.object(
            NotificationDialog,
            "success",
            side_effect=verify_success_notice_follows_commit,
        ), patch("main.AuthWindow", ObservedLoginWindow), patch.object(
            self.window,
            "close",
            side_effect=close_after_login_is_ready,
        ), patch.object(
            self.session_manager,
            "logout",
            wraps=self.session_manager.logout,
        ) as logout:
            self.window.profile_page.delete_account()
            self.app.processEvents()

        self.assertEqual(len(ObservedLoginWindow.instances), 1)
        self.assertFalse(
            ObservedLoginWindow.instances[0].session_was_authenticated_when_shown
        )
        self.assertIsNone(controller.main_window)
        logout.assert_called_once()
        ObservedLoginWindow.instances[0].close()

    def test_failed_account_deletion_does_not_transition_or_clear_session(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        ObservedLoginWindow.instances.clear()
        controller = ApplicationController(
            database=self.database,
            session_manager=self.session_manager,
            authentication_service=self.authentication_service,
        )
        controller.main_window = self.window
        self.window.logout_requested.connect(controller.handle_logout)
        password_input = QLineEdit()
        password_input.setText("IncorrectPassword123")
        fake_dialog = SimpleNamespace(
            exec=lambda: QDialog.DialogCode.Accepted,
            password_input=password_input,
        )
        with patch(
            "src.nutrition_expert.ui.profile_page.DeleteAccountDialog",
            return_value=fake_dialog,
        ), patch.object(NotificationDialog, "error"), patch(
            "main.AuthWindow", ObservedLoginWindow
        ), patch.object(
            self.session_manager,
            "logout",
            wraps=self.session_manager.logout,
        ) as logout:
            self.window.profile_page.delete_account()

        logout.assert_not_called()
        self.assertEqual(ObservedLoginWindow.instances, [])
        self.assertIs(controller.main_window, self.window)
        self.assertTrue(self.session_manager.is_authenticated())
        self.assertTrue(
            self.authentication_service.has_credentials(self.user_id)
        )

    def test_normal_window_close_keeps_shutdown_behavior(self):
        from unittest.mock import patch

        previous_quit_setting = self.app.quitOnLastWindowClosed()
        self.app.setQuitOnLastWindowClosed(True)
        ObservedLoginWindow.instances.clear()
        controller = ApplicationController(
            database=self.database,
            session_manager=self.session_manager,
            authentication_service=self.authentication_service,
        )
        controller.main_window = self.window
        self.window.logout_requested.connect(controller.handle_logout)
        self.window.show()
        self.app.processEvents()
        try:
            with patch("main.AuthWindow", ObservedLoginWindow):
                self.window.close()
                self.app.processEvents()

            self.assertFalse(self.window.isVisible())
            self.assertEqual(ObservedLoginWindow.instances, [])
            self.assertTrue(self.session_manager.is_authenticated())
            self.assertTrue(self.app.quitOnLastWindowClosed())
        finally:
            self.app.setQuitOnLastWindowClosed(previous_quit_setting)

    # --------------------------------------------------
    # DASHBOARD INTEGRATION TESTS
    # --------------------------------------------------

    def test_dashboard_is_real_page_not_placeholder(self):

        self.assertIsInstance(
            self.window.dashboard_page,
            DashboardPage,
        )

        current_dashboard = self.window.pages.widget(
            self.window.page_indices["dashboard"]
        )

        self.assertIs(
            current_dashboard,
            self.window.dashboard_page,
        )

    def test_dashboard_is_the_only_page_initialized_on_login(self):
        self.assertEqual(self.window._page_initialized, {"dashboard"})
        self.assertEqual(len(self.window.page_indices), 9)
        self.assertEqual(self.window.pages.count(), 9)

    def test_reports_initialize_on_first_navigation_and_are_reused(self):
        self.assertNotIn("reports", self.window._page_initialized)

        self.window.switch_page("reports")
        self.app.processEvents()
        first_reports_page = self.window.reports_page

        self.assertIn("reports", self.window._page_initialized)
        self.assertIs(self.window.pages.currentWidget(), first_reports_page)

        self.window.switch_page("dashboard")
        self.window.switch_page("reports")
        self.app.processEvents()

        self.assertIs(self.window.reports_page, first_reports_page)

    def test_dashboard_receives_shared_database_manager(self):

        self.assertIs(
            self.window.dashboard_page.database_manager,
            self.database,
        )

    def test_dashboard_receives_shared_session_manager(self):

        self.assertIs(
            self.window.dashboard_page.session_manager,
            self.session_manager,
        )

    def test_dashboard_uses_authenticated_user(self):

        self.assertEqual(
            self.window.dashboard_page.current_user_id,
            self.user_id,
        )

    def test_dashboard_navigation_button_opens_correct_page(self):

        self.window.navigation_buttons["dashboard"].click()

        self.app.processEvents()

        self.assertIs(
            self.window.pages.currentWidget(),
            self.window.dashboard_page,
        )

        self.assertEqual(
            self.window.page_title.text(),
            "Dashboard",
        )

    # --------------------------------------------------
    # FOOD DATABASE INTEGRATION TESTS
    # --------------------------------------------------

    def test_food_database_is_real_page_not_placeholder(self):

        self.assertIsInstance(
            self.window.food_database_page,
            FoodDatabasePage,
        )

        current_food_page = self.window.pages.widget(
            self.window.page_indices["foods"]
        )

        self.assertIs(
            current_food_page.widget(),
            self.window.food_database_page,
        )

    def test_food_database_navigation_button_opens_correct_page(self):

        self.window.navigation_buttons["foods"].click()

        self.app.processEvents()

        self.assertIs(
            self.window.pages.currentWidget().widget(),
            self.window.food_database_page,
        )

        self.assertEqual(
            self.window.page_title.text(),
            "Food Database",
        )

        self.assertEqual(
            self.window.page_subtitle.text(),
            "Explore food items and their nutritional information.",
        )

    # --------------------------------------------------
    # MEAL TRACKING INTEGRATION TESTS
    # --------------------------------------------------

    def test_meal_tracking_is_real_page_not_placeholder(self):

        self.assertIsInstance(
            self.window.meal_tracking_page,
            MealTrackingPage,
        )

        current_meal_page = self.window.pages.widget(
            self.window.page_indices["meals"]
        )

        self.assertIs(
            current_meal_page.widget(),
            self.window.meal_tracking_page,
        )

    def test_meal_tracking_receives_shared_database_manager(self):

        self.assertIs(
            self.window.meal_tracking_page.database_manager,
            self.database,
        )

    def test_meal_tracking_uses_authenticated_user(self):

        self.assertEqual(
            self.window.meal_tracking_page.current_user_id,
            self.user_id,
        )

    def test_meal_tracking_navigation_button_opens_correct_page(self):

        self.window.navigation_buttons["meals"].click()

        self.app.processEvents()

        self.assertIs(
            self.window.pages.currentWidget().widget(),
            self.window.meal_tracking_page,
        )

        self.assertEqual(
            self.window.page_title.text(),
            "Meal Tracking",
        )

        self.assertEqual(
            self.window.page_subtitle.text(),
            "Track daily food intake and meals.",
        )

    # --------------------------------------------------
    # RECOMMENDATIONS INTEGRATION TESTS
    # --------------------------------------------------

    def test_recommendations_is_real_page_not_placeholder(self):

        self.assertIsInstance(
            self.window.recommendations_page,
            RecommendationsPage,
        )

        current_recommendations_page = self.window.pages.widget(
            self.window.page_indices["recommendations"]
        ).widget()

        self.assertIs(
            current_recommendations_page,
            self.window.recommendations_page,
        )

    def test_recommendations_receives_shared_database_manager(self):

        self.assertIs(
            self.window.recommendations_page.database_manager,
            self.database,
        )

    def test_recommendations_uses_authenticated_user(self):

        self.assertEqual(
            self.window.recommendations_page.current_user_id,
            self.user_id,
        )

    def test_recommendations_navigation_button_opens_correct_page(self):

        self.window.navigation_buttons["recommendations"].click()

        self.app.processEvents()

        self.assertIs(
            self.window.pages.currentWidget().widget(),
            self.window.recommendations_page,
        )

        self.assertEqual(
            self.window.page_title.text(),
            "Recommendations",
        )

        self.assertEqual(
            self.window.page_subtitle.text(),
            "Explore personalized dietary recommendations.",
        )

    # --------------------------------------------------
    # REPORTS & ANALYTICS INTEGRATION TESTS
    # --------------------------------------------------

    def test_reports_is_real_page_not_placeholder(self):

        self.assertIsInstance(
            self.window.reports_page,
            ReportsPage,
        )

        current_reports_page = self.window.pages.widget(
            self.window.page_indices["reports"]
        )

        self.assertIs(
            current_reports_page,
            self.window.reports_page,
        )

    def test_reports_navigation_button_opens_correct_page(self):

        self.window.navigation_buttons["reports"].click()

        self.app.processEvents()

        self.assertIs(
            self.window.pages.currentWidget(),
            self.window.reports_page,
        )

        self.assertEqual(
            self.window.page_title.text(),
            "Reports & Analytics",
        )

        self.assertEqual(
            self.window.page_subtitle.text(),
            "Review nutrition summaries and progress.",
        )



    # --------------------------------------------------
    # NAVIGATION TESTS
    # --------------------------------------------------

    def test_all_navigation_buttons_switch_to_correct_pages(self):

        for page_id, button in self.window.navigation_buttons.items():

            with self.subTest(page=page_id):

                button.click()
                self.app.processEvents()

                self.assertEqual(
                    self.window.pages.currentIndex(),
                    self.window.page_indices[page_id],
                )

                self.assertEqual(
                    self.window.page_title.text(),
                    self.window.get_navigation_label(page_id),
                )

    def test_navigation_does_not_clear_authenticated_session(self):

        for page_id in self.window.page_indices:

            self.window.switch_page(page_id)

            self.assertTrue(
                self.session_manager.is_authenticated()
            )

            current_user = self.session_manager.get_current_user()

            self.assertEqual(
                current_user["user_id"],
                self.user_id,
            )


if __name__ == "__main__":
    unittest.main()
