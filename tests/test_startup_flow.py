import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QObject, Signal
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from main import ApplicationController, StartupCoordinator
from src.nutrition_expert.ui.onboarding_window import OnboardingWindow
from src.nutrition_expert.ui.splash_window import SplashWindow


class FakeSplash(QObject):
    animation_finished = Signal()
    user_closed = Signal()

    def __init__(self, animation_completed=False):
        super().__init__()
        self.animation_completed = animation_completed
        self.closed = False

    def close_for_transition(self):
        self.closed = True

    def show(self):
        pass

    def start_animation(self):
        pass


class FakeSettings:
    def __init__(self, onboarding_completed=False, introduction_completed=False):
        self.values = {
            "onboarding/completed": onboarding_completed,
            "onboarding/introduction_completed": introduction_completed,
        }
        self.synced = False

    def value(self, key, default=None, type=None):
        del type
        return self.values.get(key, default)

    def setValue(self, key, value):
        self.values[key] = value

    def sync(self):
        self.synced = True


class FakeSessionManager:
    def __init__(self, restored=False, profile=None):
        self.restored = restored
        self.profile = profile
        self.logout_called = False
        self.logout_calls = 0
        self.authenticated = restored

    def restore_session(self):
        return self.restored

    def get_current_user(self):
        return self.profile

    def logout(self):
        self.logout_called = True
        self.logout_calls += 1
        self.authenticated = False

    def is_authenticated(self):
        return self.authenticated


class FakeTransitionWindow:
    def __init__(self, on_close=None):
        self.visible = True
        self.deleted = False
        self.on_close = on_close

    def isVisible(self):
        return self.visible

    def raise_(self):
        pass

    def activateWindow(self):
        pass

    def close(self):
        if self.on_close is not None:
            self.on_close()
        self.visible = False

    def deleteLater(self):
        self.deleted = True


class FakeApplication(QObject):
    def setQuitOnLastWindowClosed(self, value):
        self.quit_on_last_window_closed = value


class TestStartupFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_controller(
        self,
        restored=False,
        profile=None,
        onboarding_completed=False,
        introduction_completed=False,
    ):
        controller = ApplicationController(
            database=object(),
            session_manager=FakeSessionManager(restored, profile),
            authentication_service=object(),
        )
        controller.settings = FakeSettings(
            onboarding_completed,
            introduction_completed,
        )
        controller.show_main_window = Mock()
        controller.show_onboarding = Mock()
        controller.show_auth_window = Mock()
        return controller

    def test_valid_saved_session_routes_to_dashboard_after_animation(self):
        profile = {"user_id": 17, "username": "returning"}
        controller = self.make_controller(restored=True, profile=profile)
        splash = FakeSplash()

        controller.start(splash_window=splash)

        controller.show_main_window.assert_not_called()
        splash.animation_finished.emit()

        controller.show_main_window.assert_called_once_with(profile)
        controller.show_auth_window.assert_not_called()
        self.assertTrue(splash.closed)

    def test_fresh_install_routes_to_existing_onboarding_entry(self):
        controller = self.make_controller()
        controller.has_existing_accounts = Mock(return_value=False)
        splash = FakeSplash()

        controller.start(splash_window=splash)
        splash.animation_finished.emit()

        controller.show_onboarding.assert_called_once_with()
        controller.show_auth_window.assert_not_called()
        self.assertTrue(splash.closed)

    def test_finishing_tour_opens_existing_registration_page(self):
        controller = ApplicationController(
            database=object(),
            session_manager=FakeSessionManager(),
            authentication_service=object(),
        )
        controller.show_auth_window = Mock()

        with patch(
            "src.nutrition_expert.ui.onboarding_window.QSettings",
            return_value=FakeSettings(),
        ):
            controller.show_onboarding()

        controller.onboarding_window.finish_intro()

        controller.show_auth_window.assert_called_once_with(
            initial_page="registration"
        )
        self.assertTrue(
            controller.onboarding_window.settings.values[
                OnboardingWindow.INTRO_COMPLETED_KEY
            ]
        )
        self.assertFalse(
            controller.onboarding_window.settings.values[
                OnboardingWindow.COMPLETED_KEY
            ]
        )
        controller.onboarding_window.close()

    def test_existing_logged_out_install_routes_to_login(self):
        controller = self.make_controller()
        controller.has_existing_accounts = Mock(return_value=True)
        splash = FakeSplash()

        controller.start(splash_window=splash)
        splash.animation_finished.emit()

        controller.show_auth_window.assert_called_once_with(initial_page="login")
        controller.show_onboarding.assert_not_called()
        self.assertTrue(controller.settings.synced)
        self.assertTrue(splash.closed)

    def test_completed_onboarding_logged_out_user_routes_to_login(self):
        controller = self.make_controller(onboarding_completed=True)
        splash = FakeSplash()

        controller.start(splash_window=splash)
        splash.animation_finished.emit()

        controller.show_auth_window.assert_called_once_with(initial_page="login")
        controller.show_onboarding.assert_not_called()
        self.assertTrue(splash.closed)

    def test_completed_tour_without_account_routes_to_registration(self):
        controller = self.make_controller(introduction_completed=True)
        controller.has_existing_accounts = Mock(return_value=False)
        splash = FakeSplash()

        controller.start(splash_window=splash)
        splash.animation_finished.emit()

        controller.show_auth_window.assert_called_once_with(
            initial_page="registration"
        )
        controller.show_onboarding.assert_not_called()
        self.assertTrue(splash.closed)

    def test_completed_tour_with_existing_account_routes_to_login(self):
        controller = self.make_controller(introduction_completed=True)
        controller.has_existing_accounts = Mock(return_value=True)
        splash = FakeSplash()

        controller.start(splash_window=splash)
        splash.animation_finished.emit()

        controller.show_auth_window.assert_called_once_with(initial_page="login")
        controller.show_onboarding.assert_not_called()
        self.assertTrue(controller.settings.synced)
        self.assertTrue(splash.closed)

    def test_logout_returns_to_login(self):
        controller = self.make_controller(restored=True)
        old_window = FakeTransitionWindow()
        controller.main_window = old_window
        login_window = FakeTransitionWindow()

        def show_login(**kwargs):
            self.assertEqual(kwargs, {"initial_page": "login"})
            self.assertFalse(controller.session_manager.is_authenticated())
            login_window.visible = True
            controller.auth_window = login_window

        controller.show_auth_window.side_effect = show_login

        def verify_handoff_order():
            self.assertTrue(login_window.isVisible())
            self.assertFalse(controller.session_manager.is_authenticated())

        old_window.on_close = verify_handoff_order
        controller.handle_logout()

        controller.show_auth_window.assert_called_once_with(initial_page="login")
        self.assertEqual(controller.session_manager.logout_calls, 1)
        self.assertFalse(old_window.isVisible())
        self.assertTrue(old_window.deleted)
        self.assertTrue(login_window.isVisible())
        self.assertIsNone(controller.main_window)

        # A late duplicate signal from the closing window cannot open another
        # Login window or clear settings a second time.
        controller.handle_logout()
        controller.show_auth_window.assert_called_once_with(initial_page="login")
        self.assertEqual(controller.session_manager.logout_calls, 1)

    def test_preview_bypasses_saved_state_and_opens_tour_after_splash(self):
        database = Mock()
        session_manager = FakeSessionManager(restored=True, profile={"id": 9})
        controller = ApplicationController(
            database=database,
            session_manager=session_manager,
            authentication_service=object(),
            preview_onboarding=True,
        )
        controller.show_onboarding = Mock()
        splash = FakeSplash()

        controller.start(splash_window=splash)

        self.assertIsNone(controller.settings)
        self.assertFalse(controller._startup_target[1])
        controller.show_onboarding.assert_not_called()
        self.assertFalse(session_manager.logout_called)
        splash.animation_finished.emit()

        controller.show_onboarding.assert_called_once_with(preview_mode=True)
        self.assertFalse(session_manager.logout_called)
        database.get_connection.assert_not_called()
        self.assertTrue(splash.closed)

    def test_preview_tour_does_not_persist_completion_settings(self):
        settings = Mock()
        with patch("src.nutrition_expert.ui.onboarding_window.QSettings", return_value=settings):
            window = OnboardingWindow(persist_progress=False)

        window.finish_intro()
        window.complete_onboarding()

        settings.setValue.assert_not_called()
        settings.sync.assert_not_called()
        window.close()

    def test_preview_coordinator_skips_database_worker(self):
        app = FakeApplication()
        splash = FakeSplash()
        coordinator = StartupCoordinator(
            app,
            splash,
            preview_onboarding=True,
        )

        coordinator.begin()

        self.assertFalse(coordinator.thread.isRunning())
        self.assertFalse(coordinator.database_ready)
        self.assertIsNone(coordinator.controller.onboarding_window)
        splash.animation_finished.emit()

        self.assertIsNotNone(coordinator.controller.onboarding_window)
        self.assertFalse(coordinator.controller.onboarding_window.persist_progress)
        coordinator.controller.onboarding_window.close()

    def test_progress_animation_reaches_full_and_emits_once(self):
        splash = SplashWindow()
        splash.animation.setDuration(80)
        finished = QSignalSpy(splash.animation_finished)

        splash.start_animation()
        QTest.qWait(150)

        self.assertEqual(splash.progress.value(), 100)
        self.assertEqual(finished.count(), 1)
        splash.close_for_transition()


if __name__ == "__main__":
    unittest.main()
