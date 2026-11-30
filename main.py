
import os
import sys
import argparse

from PySide6.QtCore import QObject, QSettings, QThread, QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import QApplication

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.database.food_catalog_sync import (
    sync_complete_food_catalog,
)
from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.services.authentication_service import (
    AuthenticationService,
)
from src.nutrition_expert.ui.auth_window import AuthWindow
from src.nutrition_expert.ui.main_window import MainWindow
from src.nutrition_expert.ui.onboarding_window import OnboardingWindow
from src.nutrition_expert.ui.notifications import NotificationDialog
from src.nutrition_expert.ui.splash_window import SplashWindow
from src.nutrition_expert.ui.theme import (
    apply_theme,
    application_icon,
    install_live_theme_watcher,
)


class ApplicationController(QObject):
    """Controls onboarding, authentication, and main application windows."""

    def __init__(
        self,
        database,
        session_manager,
        authentication_service,
        preview_onboarding=False,
    ):
        super().__init__()

        self.database = database
        self.session_manager = session_manager
        self.authentication_service = authentication_service
        self.preview_onboarding = preview_onboarding

        self.onboarding_window = None
        self.auth_window = None
        self.main_window = None
        self.splash_window = None
        self._startup_target = None
        self._startup_opened = False
        self._auth_transition_in_progress = False

        self.settings = None
        if not preview_onboarding:
            self.settings = QSettings(
                OnboardingWindow.SETTINGS_ORGANIZATION,
                OnboardingWindow.SETTINGS_APPLICATION,
            )

    def has_existing_accounts(self):
        """Check whether this installation already contains user accounts."""

        connection = self.database.get_connection()

        try:
            profile_count = connection.execute(
                "SELECT COUNT(*) FROM user_profiles"
            ).fetchone()[0]

            credential_count = connection.execute(
                "SELECT COUNT(*) FROM user_credentials"
            ).fetchone()[0]

            return profile_count > 0 or credential_count > 0

        finally:
            connection.close()

    def start(self, splash_window=None):
        """Restore a session or determine which window to display."""

        if self.preview_onboarding:
            # Preview bypasses all session, settings, and database routing.
            self._startup_target = ("onboarding", False)
        else:
            try:
                # A valid saved session always takes priority.
                if self.session_manager.restore_session():
                    profile = self.session_manager.get_current_user()
                    self._startup_target = ("dashboard", profile)
                else:
                    onboarding_completed = self.settings.value(
                        OnboardingWindow.COMPLETED_KEY,
                        False,
                        type=bool,
                    )
                    introduction_completed = self.settings.value(
                        OnboardingWindow.INTRO_COMPLETED_KEY,
                        False,
                        type=bool,
                    )

                    # Existing installations should never see first-launch onboarding.
                    if not onboarding_completed and self.has_existing_accounts():
                        self.settings.setValue(
                            OnboardingWindow.COMPLETED_KEY,
                            True,
                        )
                        self.settings.sync()
                        onboarding_completed = True

                    if onboarding_completed:
                        self._startup_target = ("login", None)
                    elif introduction_completed:
                        # The intro is complete, but the user has not signed in.
                        # Start at login; registration remains available there.
                        self._startup_target = ("login", None)
                    else:
                        self._startup_target = ("onboarding", False)

            except Exception as error:
                self.session_manager.logout()

                NotificationDialog.error(
                    None,
                    "Startup Error",
                    f"Unable to initialize the application.\n\n{error}",
                )

                self._startup_target = ("login", None)

        self.splash_window = splash_window
        if splash_window is None:
            self._open_startup_target()
            return

        splash_window.animation_finished.connect(self._open_startup_target)
        if splash_window.animation_completed:
            QTimer.singleShot(0, self._open_startup_target)

    def _open_startup_target(self):
        """Open the existing startup destination once the splash has finished."""

        if self._startup_opened or self._startup_target is None:
            return
        self._startup_opened = True
        destination, value = self._startup_target

        try:
            if destination == "dashboard":
                self.show_main_window(value)
            elif destination == "onboarding":
                if self.preview_onboarding:
                    self.show_onboarding(preview_mode=True)
                else:
                    self.show_onboarding()
            elif destination == "registration":
                self.show_auth_window(initial_page="registration")
            else:
                self.show_auth_window(initial_page="login")
        except Exception as error:
            if self.session_manager is not None:
                self.session_manager.logout()
            NotificationDialog.error(
                None,
                "Startup Error",
                f"Unable to initialize the application.\n\n{error}",
            )
            self.show_auth_window(initial_page="login")
        finally:
            if self.splash_window is not None:
                self.splash_window.close_for_transition()
                self.splash_window = None

    def show_onboarding(self, resume_at_choice=False, preview_mode=False):
        """Display the introduction or resume at its existing account-choice step."""

        self.onboarding_window = OnboardingWindow(
            start_at_choice=resume_at_choice,
            persist_progress=not preview_mode,
        )

        self.onboarding_window.login_requested.connect(
            self.open_login
        )

        self.onboarding_window.create_account_requested.connect(
            self.open_registration
        )

        if resume_at_choice:
            self.onboarding_window.show()
        else:
            self.onboarding_window.showMaximized()

    def open_login(self):
        """Open authentication on the login page."""

        self.show_auth_window(initial_page="login")

    def open_registration(self):
        """Open authentication directly on registration."""

        self.show_auth_window(initial_page="registration")

    def show_auth_window(self, initial_page="login"):
        """Display the requested authentication page."""

        self.auth_window = AuthWindow(
            authentication_service=self.authentication_service,
            session_manager=self.session_manager,
            initial_page=initial_page,
        )

        self.auth_window.authenticated.connect(
            self.show_main_window
        )

        self.auth_window.show()

    def show_main_window(self, authenticated_profile):
        """Display the main application after authentication."""

        try:
            self.main_window = MainWindow(
                database_manager=self.database,
                session_manager=self.session_manager,
                authentication_service=self.authentication_service,
            )

            self.main_window.logout_requested.connect(
                self.handle_logout
            )

            self.main_window.show()

        except Exception as error:
            self.session_manager.logout()

            NotificationDialog.error(
                None,
                "Application Error",
                f"Unable to open the main application.\n\n{error}",
            )

            self.show_auth_window(initial_page="login")

    def handle_logout(self):
        """Show Login before closing the authenticated application window."""

        if self._auth_transition_in_progress or self.main_window is None:
            return

        current_window = self.main_window
        self._auth_transition_in_progress = True

        try:
            # Account deletion clears the session in its service immediately
            # after commit. Ordinary logout reaches this controller with an
            # authenticated session, so the session is cleared here exactly
            # once in either path.
            if (
                self.session_manager is not None
                and self.session_manager.is_authenticated()
            ):
                self.session_manager.logout()

            self.show_auth_window(initial_page="login")
            login_window = self.auth_window
            if login_window is None or not login_window.isVisible():
                raise RuntimeError("The Login window could not be displayed.")

            login_window.raise_()
            login_window.activateWindow()

            # Keep the old window and its reference until Login is visible.
            # Having two visible windows during this short handoff also keeps
            # quitOnLastWindowClosed from ending the event loop.
            current_window.close()
            current_window.deleteLater()
            self.main_window = None

        except Exception as error:
            # Fail closed if a replacement Login window cannot be displayed.
            if (
                self.session_manager is not None
                and self.session_manager.is_authenticated()
            ):
                self.session_manager.logout()

            NotificationDialog.error(
                current_window,
                "Login Unavailable",
                f"Unable to return to Login. The application will close.\n\n{error}",
            )
            current_window.close()
            current_window.deleteLater()
            self.main_window = None
            app = QApplication.instance()
            if app is not None:
                app.quit()

        finally:
            self._auth_transition_in_progress = False


def main(argv=None):

    parser = argparse.ArgumentParser(description="Nutrition Expert System")
    parser.add_argument(
        "--preview-onboarding",
        action="store_true",
        help="Show the splash and onboarding tour without reading or changing saved app state.",
    )
    args, qt_args = parser.parse_known_args(argv)

    app = QApplication([sys.argv[0], *qt_args])
    app.setApplicationName("Nutrition Expert System")
    app.setOrganizationName("NutritionExpertSystem")
    app.setWindowIcon(application_icon())
    apply_theme(app)

    if (
        not getattr(sys, "frozen", False)
        and os.environ.get("NUTRITION_DEV_HOT_RELOAD") == "1"
    ):
        install_live_theme_watcher(app)

    app.setQuitOnLastWindowClosed(False)
    splash = SplashWindow()
    coordinator = StartupCoordinator(
        app,
        splash,
        preview_onboarding=args.preview_onboarding,
    )
    app._nutrition_startup_coordinator = coordinator
    coordinator.begin()
    return app.exec()


class DatabaseInitializationWorker(QObject):
    """Initialize the existing database without blocking the splash animation."""

    initialized = Signal(object)
    failed = Signal(str)

    @Slot()
    def initialize(self):
        try:
            database = DatabaseManager()
            is_new_database = not database.database_path.exists()
            database.initialize_database()
            if getattr(sys, "frozen", False) and is_new_database:
                from src.nutrition_expert.database.default_data import (
                    seed_default_reference_data,
                )

                seed_default_reference_data(database)
            else:
                # Existing AppData databases receive only missing sourced
                # reference rows and the required all-foods-active policy.
                sync_complete_food_catalog(database)
            self.initialized.emit(database)
        except Exception as error:
            self.failed.emit(str(error))


class StartupCoordinator(QObject):
    """Bridge asynchronous database setup to the existing window controller."""

    def __init__(self, app, splash, preview_onboarding=False):
        super().__init__(app)
        self.app = app
        self.splash = splash
        self.preview_onboarding = preview_onboarding
        self.database_ready = False
        self.close_requested = False
        self.controller = None

        self.thread = QThread(self)
        self.worker = DatabaseInitializationWorker()
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.initialize)
        self.worker.initialized.connect(self._on_database_initialized)
        self.worker.failed.connect(self._on_database_failed)
        self.worker.initialized.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        self.splash.user_closed.connect(self._on_splash_closed)

    def begin(self):
        self.splash.show()
        self.splash.start_animation()
        if self.preview_onboarding:
            # Keep the normal splash, but avoid database/session startup entirely.
            self.app.setQuitOnLastWindowClosed(True)
            self.controller = ApplicationController(
                database=None,
                session_manager=None,
                authentication_service=None,
                preview_onboarding=True,
            )
            self.controller.start(splash_window=self.splash)
        else:
            self.thread.start()

    @Slot()
    def _on_splash_closed(self):
        self.close_requested = True
        if self.database_ready:
            self.app.quit()

    @Slot(object)
    def _on_database_initialized(self, database):
        self.database_ready = True
        if self.close_requested:
            self.app.quit()
            return

        self.app.setQuitOnLastWindowClosed(True)
        try:
            session_manager = SessionManager(database_manager=database)
            authentication_service = AuthenticationService(
                database_manager=database,
                session_manager=session_manager,
            )
            self.controller = ApplicationController(
                database=database,
                session_manager=session_manager,
                authentication_service=authentication_service,
            )
            self.controller.start(splash_window=self.splash)
        except Exception as error:
            self.splash.close_for_transition()
            NotificationDialog.error(
                None,
                "Startup Error",
                f"Unable to start the Nutrition Expert System.\n\n{error}",
            )
            self.app.exit(1)

    @Slot(str)
    def _on_database_failed(self, message):
        self.database_ready = True
        self.splash.close_for_transition()
        NotificationDialog.error(
            None,
            "Startup Error",
            f"Unable to start the Nutrition Expert System.\n\n{message}",
        )
        self.app.exit(1)


if __name__ == "__main__":
    sys.exit(main())
