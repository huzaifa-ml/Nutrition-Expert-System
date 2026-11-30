import unittest
import tempfile

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.nutrition_expert.ui.onboarding_window import OnboardingWindow


class MemorySettings:
    def __init__(self):
        self.values = {}
        self.sync_count = 0

    def setValue(self, key, value):
        self.values[key] = value

    def sync(self):
        self.sync_count += 1


class TestOnboardingTour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.settings_directory = tempfile.TemporaryDirectory()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            cls.settings_directory.name,
        )

    @classmethod
    def tearDownClass(cls):
        cls.settings_directory.cleanup()

    def make_window(self, start_at_choice=False):
        window = OnboardingWindow(start_at_choice=start_at_choice)
        window.settings = MemorySettings()
        self.addCleanup(window.close)
        return window

    def test_next_buttons_move_through_three_pages_then_finish(self):
        window = self.make_window()
        registration_requests = []
        window.create_account_requested.connect(
            lambda: registration_requests.append(True)
        )

        window.next_buttons[0].click()
        self.assertEqual(window.pages.currentIndex(), 1)
        self.assertTrue(window.dot_buttons[0][1].isChecked())

        window.next_buttons[1].click()
        self.assertEqual(window.pages.currentIndex(), 2)
        self.assertTrue(window.dot_buttons[1][2].isChecked())

        window.next_buttons[2].click()
        self.assertEqual(window.pages.currentIndex(), 2)
        self.assertEqual(registration_requests, [True])
        self.assertTrue(
            window.settings.values[OnboardingWindow.INTRO_COMPLETED_KEY]
        )
        self.assertNotIn(OnboardingWindow.COMPLETED_KEY, window.settings.values)

    def test_page_fade_finishes_and_restores_sharp_widget_rendering(self):
        window = self.make_window()

        window._go_to_intro_page(1)
        QTest.qWait(240)

        self.assertEqual(window.pages.currentIndex(), 1)
        self.assertIsNone(window.intro_pages[1].graphicsEffect())

    def test_get_started_skips_directly_to_registration(self):
        window = self.make_window()
        registration_requests = []
        window.create_account_requested.connect(
            lambda: registration_requests.append(True)
        )

        window.skip_buttons[0].click()

        self.assertEqual(window.pages.currentIndex(), 0)
        self.assertEqual(registration_requests, [True])
        self.assertTrue(
            window.settings.values[OnboardingWindow.INTRO_COMPLETED_KEY]
        )
        self.assertNotIn(OnboardingWindow.COMPLETED_KEY, window.settings.values)

    def test_get_started_skips_from_each_tour_page_to_registration(self):
        for page_index in range(3):
            with self.subTest(page=page_index + 1):
                window = self.make_window()
                registration_requests = []
                window.create_account_requested.connect(
                    lambda: registration_requests.append(True)
                )
                window._set_page(page_index, animate=False)
                window.skip_buttons[page_index].click()
                self.assertEqual(registration_requests, [True])
                self.assertTrue(
                    window.settings.values[OnboardingWindow.INTRO_COMPLETED_KEY]
                )
                self.assertNotIn(
                    OnboardingWindow.COMPLETED_KEY,
                    window.settings.values,
                )
                window.close()

    def test_closing_before_finishing_tour_does_not_complete_it(self):
        window = self.make_window()

        window.next_buttons[0].click()
        window.next_buttons[1].click()
        window.close()

        self.assertNotIn(
            OnboardingWindow.INTRO_COMPLETED_KEY,
            window.settings.values,
        )
        self.assertNotIn(OnboardingWindow.COMPLETED_KEY, window.settings.values)

    def test_choice_actions_complete_existing_onboarding_state(self):
        window = self.make_window(start_at_choice=True)
        login_requested = []
        window.login_requested.connect(lambda: login_requested.append(True))

        window.open_login()

        self.assertEqual(login_requested, [True])
        self.assertTrue(
            window.settings.values[OnboardingWindow.INTRO_COMPLETED_KEY]
        )
        self.assertTrue(window.settings.values[OnboardingWindow.COMPLETED_KEY])

    def test_completed_tour_can_resume_directly_at_choice_page(self):
        window = self.make_window(start_at_choice=True)

        self.assertEqual(window.pages.currentIndex(), 3)

    def test_tour_completion_persists_without_completing_account_choice(self):
        window = OnboardingWindow()
        self.addCleanup(window.close)
        window.settings = QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            OnboardingWindow.SETTINGS_ORGANIZATION,
            OnboardingWindow.SETTINGS_APPLICATION,
        )

        window.finish_intro()
        persisted = QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            OnboardingWindow.SETTINGS_ORGANIZATION,
            OnboardingWindow.SETTINGS_APPLICATION,
        )

        self.assertTrue(
            persisted.value(OnboardingWindow.INTRO_COMPLETED_KEY, False, type=bool)
        )
        self.assertFalse(
            persisted.value(OnboardingWindow.COMPLETED_KEY, False, type=bool)
        )

    def test_all_three_pages_reference_existing_local_photography(self):
        window = self.make_window()

        self.assertEqual(len(window.intro_pages), 3)
        expected = (
            "onboarding_welcome.jpg",
            "onboarding_about.jpg",
            "onboarding_tracking.jpg",
        )
        for page, image_name in zip(window.intro_pages, expected):
            self.assertFalse(page._source.isNull())
            self.assertEqual(page.image_path.name, image_name)


if __name__ == "__main__":
    unittest.main()
