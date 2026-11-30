import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.authentication_service import AuthenticationService
from src.nutrition_expert.ui.meal_tracking_page import MealTrackingPage
from src.nutrition_expert.ui.phase2_pages import DailyMealLogPage


class TestMealTrackingPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.original_hash_iterations = AuthenticationService.HASH_ITERATIONS
        AuthenticationService.HASH_ITERATIONS = 1000
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database = DatabaseManager(Path(self.temp_directory.name) / "tracking.db")
        self.database.initialize_database()
        self.session_manager = SessionManager()
        self.authentication_service = AuthenticationService(self.database, self.session_manager)
        self.user_id = self.authentication_service.create_account(
            name="Meal Tracking Test User", username="tracking_user", age=22,
            sex="male", height_cm=175, weight_kg=70, activity_level="moderate",
            goal="maintenance", password="SecurePass123",
            security_answers={"first_school": "Test School", "first_pet": "Tommy", "birth_city": "Peshawar"},
        )
        profile = self.authentication_service.authenticate("tracking_user", "SecurePass123")
        self.session_manager.login(profile)
        connection = self.database.get_connection()
        try:
            cursor = connection.execute(
                "INSERT INTO foods(name,category,preparation,is_active,dietary_type) VALUES(?,?,?,?,?)",
                ("Tracking Test Apple", "Fruit", "Raw", 1, "vegetarian"),
            )
            self.food_id = cursor.lastrowid
            connection.commit()
        finally:
            connection.close()
        self.page = MealTrackingPage(self.database, self.session_manager)
        self.log_page = DailyMealLogPage(self.database, self.session_manager)
        self.app.processEvents()

    def tearDown(self):
        self.page.close()
        self.log_page.close()
        self.session_manager.logout()
        self.temp_directory.cleanup()
        AuthenticationService.HASH_ITERATIONS = self.original_hash_iterations

    def test_tracking_page_initializes_for_authenticated_user(self):
        self.assertEqual(self.page.current_user_id, self.user_id)
        self.assertEqual(set(self.page.meal_cards), {"breakfast", "lunch", "dinner", "snack"})

    def test_tracking_requires_database_and_session(self):
        with self.assertRaises(ValueError):
            MealTrackingPage(None, self.session_manager)
        with self.assertRaises(ValueError):
            MealTrackingPage(self.database, None)

    def test_tracking_has_no_meal_entry_form(self):
        self.assertEqual(self.page.add_button.text(), "Open Daily Meal Log")
        self.assertFalse(hasattr(self.page, "_add_meal"))
        self.assertFalse(hasattr(self.page, "meal_table"))

    def test_tracking_navigation_opens_log_signal(self):
        opened = []
        self.page.log_requested.connect(lambda: opened.append(True))
        self.page.add_button.click()
        self.assertEqual(opened, [True])

    def test_tracking_shows_actual_food_consumption(self):
        meal_date = self.page._get_selected_date()
        meal_id = self.page.meal_service.create_meal_log(
            self.user_id, self.food_id, 150, "breakfast", meal_date
        )
        self.page.refresh_data()
        self.assertIn("Tracking Test Apple", self.page.meal_cards["breakfast"].text())
        self.assertIn("150 g", self.page.meal_cards["breakfast"].text())
        self.page.meal_service.delete_meal_log(self.user_id, meal_id)

    def test_tracking_date_selector_filters_actual_logs(self):
        meal_date = self.page._get_selected_date()
        self.page.meal_service.create_meal_log(
            self.user_id, self.food_id, 100, "lunch", meal_date
        )
        self.page.refresh_data()
        self.assertIn("Tracking Test Apple", self.page.meal_cards["lunch"].text())
        self.page.date_selector.setDate(self.page.date_selector.date().addDays(-1))
        self.app.processEvents()
        self.assertIn("No intake recorded", self.page.meal_cards["lunch"].text())

    def test_daily_log_exposes_four_meal_sections_and_date_picker(self):
        self.assertEqual(set(self.log_page.meal_cards), {"breakfast", "lunch", "dinner", "snack"})
        self.assertEqual(self.log_page._day(), self.page._get_selected_date())
        self.assertIn("No breakfast recorded yet", self.log_page.meal_cards["breakfast"][1].text())

    def test_daily_log_records_multiple_actual_foods_by_category(self):
        day = self.log_page._day()
        for meal, quantity in (("breakfast", 100), ("breakfast", 150), ("lunch", 200), ("dinner", 250), ("snack", 50)):
            self.log_page.logs.create_meal_log(self.user_id, self.food_id, quantity, meal, day)
        self.log_page.refresh_data()
        self.assertIn("2 food entries", self.log_page.meal_cards["breakfast"][1].text())
        self.assertIn("1 food entry", self.log_page.meal_cards["lunch"][1].text())
        self.assertIn("1 food entry", self.log_page.meal_cards["dinner"][1].text())
        self.assertIn("1 food entry", self.log_page.meal_cards["snack"][1].text())

    def test_daily_log_date_selector_filters_saved_foods(self):
        self.log_page.logs.create_meal_log(self.user_id, self.food_id, 100, "breakfast", self.log_page._day())
        self.log_page.date.setDate(self.log_page.date.date().addDays(-1))
        self.app.processEvents()
        self.assertIn("No breakfast recorded yet", self.log_page.meal_cards["breakfast"][1].text())


if __name__ == "__main__":
    unittest.main()
