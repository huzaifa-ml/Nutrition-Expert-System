
import os
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate, QCoreApplication, QEvent
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QTableWidget,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.authentication_service import (
    AuthenticationService,
)
from src.nutrition_expert.ui.reports_page import ReportsPage


class TestReportsPage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()

        if cls.app is None:
            cls.app = QApplication([])

    def setUp(self):
        self.original_hash_iterations = (
            AuthenticationService.HASH_ITERATIONS
        )

        AuthenticationService.HASH_ITERATIONS = 1000

        self.temp_directory = tempfile.TemporaryDirectory()

        database_path = (
            Path(self.temp_directory.name)
            / "reports_page_test.db"
        )

        self.database = DatabaseManager(database_path)
        self.database.initialize_database()

        self.session_manager = SessionManager()

        self.authentication_service = AuthenticationService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.user_id = self.authentication_service.create_account(
            name="Reports Test User",
            username="reports_test",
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
            "reports_test",
            "SecurePass123",
        )

        self.assertIsNotNone(profile)
        self.session_manager.login(profile)

        self.mock_service_patch = patch(
            "src.nutrition_expert.ui.reports_page."
            "NutritionReportService"
        )

        self.mock_service_class = self.mock_service_patch.start()

        # Preserve the real service's validation constant.
        # The class itself is mocked, but this constant must remain
        # an integer because ReportsPage uses it for date validation.
        self.mock_service_class.MAX_REPORT_DAYS = 366

        self.mock_service = self.mock_service_class.return_value

        self.mock_service.get_date_range_report.return_value = (
            self._success_result()
        )

        self.page = ReportsPage(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.page.show()
        self.app.processEvents()

    def tearDown(self):
        if hasattr(self, "page") and self.page is not None:
            self.page.close()
            self.page.deleteLater()
            self.page = None

        self.session_manager.logout()

        self.mock_service_patch.stop()

        QCoreApplication.sendPostedEvents(
            None,
            QEvent.Type.DeferredDelete,
        )
        self.app.processEvents()

        self.temp_directory.cleanup()

        AuthenticationService.HASH_ITERATIONS = (
            self.original_hash_iterations
        )

    # --------------------------------------------------
    # TEST FIXTURES
    # --------------------------------------------------

    def _success_result(self):
        today = QDate.currentDate().toString("yyyy-MM-dd")
        yesterday = QDate.currentDate().addDays(-1).toString(
            "yyyy-MM-dd"
        )

        return {
            "user_id": self.user_id,
            "user_name": "Reports Test User",
            "start_date": yesterday,
            "end_date": today,
            "day_count": 2,
            "total_logged_food_count": 3,
            "days_with_meals": 2,
            "days_without_meals": 0,

            "daily_reports": [],

            "calorie_trends": [
                {
                    "date": yesterday,
                    "status": "calculated",
                    "daily_target": 2200,
                    "consumed": 1800,
                    "remaining_or_over": 400,
                    "percentage_consumed": 81.82,
                },
                {
                    "date": today,
                    "status": "calculated",
                    "daily_target": 2200,
                    "consumed": 1500,
                    "remaining_or_over": 700,
                    "percentage_consumed": 68.18,
                },
            ],

            "nutrient_trends": {
                "Energy": {
                    "unit": "kcal",
                    "daily_values": [],
                    "total": 3300,
                    "partial_total": 3300,
                    "complete": True,
                    "logged_days": 2,
                    "complete_logged_days": 2,
                    "known_food_count": 3,
                    "missing_food_count": 0,
                },
                "Protein": {
                    "unit": "g",
                    "daily_values": [
                        {
                            "date": yesterday,
                            "total": 45,
                            "complete": True,
                            "has_logged_foods": True,
                        },
                        {
                            "date": today,
                            "total": 55,
                            "complete": True,
                            "has_logged_foods": True,
                        },
                    ],
                    "total": 100,
                    "partial_total": 100,
                    "complete": True,
                    "logged_days": 2,
                    "complete_logged_days": 2,
                    "known_food_count": 3,
                    "missing_food_count": 0,
                },
                "Carbohydrate": {
                    "unit": "g",
                    "daily_values": [
                        {
                            "date": yesterday,
                            "total": 120,
                            "complete": True,
                            "has_logged_foods": True,
                        },
                        {
                            "date": today,
                            "total": None,
                            "complete": False,
                            "partial_total": 60,
                            "has_logged_foods": True,
                        },
                    ],
                    "total": None,
                    "partial_total": 180,
                    "complete": False,
                    "logged_days": 2,
                    "complete_logged_days": 1,
                    "known_food_count": 2,
                    "missing_food_count": 1,
                },
            },

            "meal_distribution": {
                "breakfast": {
                    "food_count": 1,
                    "logged_days": 1,
                    "energy_total": 500,
                    "partial_energy_total": 500,
                    "energy_complete": True,
                    "daily_values": [],
                },
                "lunch": {
                    "food_count": 1,
                    "logged_days": 1,
                    "energy_total": 700,
                    "partial_energy_total": 700,
                    "energy_complete": True,
                    "daily_values": [],
                },
                "dinner": {
                    "food_count": 1,
                    "logged_days": 1,
                    "energy_total": None,
                    "partial_energy_total": 400,
                    "energy_complete": False,
                    "daily_values": [],
                },
                "snack": {
                    "food_count": 0,
                    "logged_days": 0,
                    "energy_total": None,
                    "partial_energy_total": 0,
                    "energy_complete": False,
                    "daily_values": [],
                },
            },

            "food_group_trends": {
                "whole_grains_g": {
                    "unit": "g",
                    "daily_values": [],
                    "total": 150,
                    "available": True,
                    "logged_days": 2,
                    "complete_logged_days": 2,
                },
                "pulses_g": {
                    "unit": "g",
                    "daily_values": [],
                    "total": 100,
                    "available": True,
                    "logged_days": 2,
                    "complete_logged_days": 2,
                },
                "fruits_g": {
                    "unit": "g",
                    "daily_values": [],
                    "total": None,
                    "available": False,
                    "logged_days": 2,
                    "complete_logged_days": 1,
                },
            },

            "data_quality": {
                "total_days": 2,
                "days_with_meals": 2,
                "days_without_meals": 0,
                "days_with_incomplete_nutrients": 1,
                "days_with_incomplete_energy": 0,
                "days_with_incomplete_food_groups": 1,
                "days_with_invalid_quantities": 0,
                "days_with_invalid_meal_types": 0,
                "days_with_invalid_food_records": 0,
                "days_with_duplicate_entries": 0,
            },
        }

    def _set_service_result(self, result):
        self.mock_service.get_date_range_report.return_value = result
        self.page.refresh_data()

        # Qt defers deleteLater() destruction. Process those events
        # before searching for refreshed child widgets.
        QCoreApplication.sendPostedEvents(
            None,
            QEvent.Type.DeferredDelete,
        )
        self.app.processEvents()

    def _table_text(self, table):
        values = []

        for row in range(table.rowCount()):
            for column in range(table.columnCount()):
                item = table.item(row, column)

                if item is not None:
                    values.append(item.text())

        return values

    # --------------------------------------------------
    # INITIALIZATION TESTS
    # --------------------------------------------------

    def test_page_initializes_successfully(self):
        self.assertIsNotNone(self.page)

        self.assertEqual(
            self.page.current_user_id,
            self.user_id,
        )

    def test_page_requires_database_manager(self):
        with self.assertRaises(ValueError):
            ReportsPage(
                database_manager=None,
                session_manager=self.session_manager,
            )

    def test_page_requires_session_manager(self):
        with self.assertRaises(ValueError):
            ReportsPage(
                database_manager=self.database,
                session_manager=None,
            )

    def test_page_requires_authenticated_user(self):
        unauthenticated_session = SessionManager()

        with self.assertRaises(PermissionError):
            ReportsPage(
                database_manager=self.database,
                session_manager=unauthenticated_session,
            )

    def test_page_uses_authenticated_user(self):
        self.assertEqual(
            self.page.current_user_id,
            self.session_manager.get_current_user_id(),
        )

    def test_report_service_is_initialized(self):
        self.mock_service_class.assert_called_once_with(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

    # --------------------------------------------------
    # INITIAL REPORT REQUEST TESTS
    # --------------------------------------------------

    def test_initial_load_requests_date_range_report(self):
        start_date = self.page.start_date_edit.date().toString(
            "yyyy-MM-dd"
        )

        end_date = self.page.end_date_edit.date().toString(
            "yyyy-MM-dd"
        )

        self.mock_service.get_date_range_report.assert_called_once_with(
            user_id=self.user_id,
            start_date=start_date,
            end_date=end_date,
        )

    def test_initial_report_is_stored(self):
        self.assertIsNotNone(self.page.current_report)

        self.assertEqual(
            self.page.current_report["user_id"],
            self.user_id,
        )

    def test_generate_button_is_enabled_after_loading(self):
        self.assertTrue(
            self.page.generate_button.isEnabled()
        )

    def test_success_status_is_displayed(self):
        self.assertIn(
            "Reports Test User",
            self.page.status_label.text(),
        )

        self.assertIsNone(self.page.last_error)

    # --------------------------------------------------
    # DATE SELECTION TESTS
    # --------------------------------------------------

    def test_date_range_selection_requests_new_report(self):
        start_date = QDate.currentDate().addDays(-13)
        end_date = QDate.currentDate().addDays(-7)

        self.page.start_date_edit.setDate(start_date)
        self.page.end_date_edit.setDate(end_date)

        self.page.generate_button.click()
        self.app.processEvents()

        self.mock_service.get_date_range_report.assert_called_with(
            user_id=self.user_id,
            start_date=start_date.toString("yyyy-MM-dd"),
            end_date=end_date.toString("yyyy-MM-dd"),
        )

    def test_last_seven_days_button_updates_date_range(self):
        self.page.reset_button.click()
        self.app.processEvents()

        today = QDate.currentDate()

        self.assertEqual(
            self.page.start_date_edit.date(),
            today.addDays(-6),
        )

        self.assertEqual(
            self.page.end_date_edit.date(),
            today,
        )

    def test_last_seven_days_button_generates_report(self):
        initial_call_count = (
            self.mock_service.get_date_range_report.call_count
        )

        self.page.reset_button.click()
        self.app.processEvents()

        self.assertEqual(
            self.mock_service.get_date_range_report.call_count,
            initial_call_count + 1,
        )

    def test_reversed_date_range_is_rejected(self):
        today = QDate.currentDate()

        self.page.start_date_edit.setDate(today)
        self.page.end_date_edit.setDate(
            today.addDays(-1)
        )

        initial_call_count = (
            self.mock_service.get_date_range_report.call_count
        )

        self.page.refresh_data()

        self.assertIsNone(self.page.current_report)

        self.assertIn(
            "start date cannot be later",
            self.page.status_label.text().lower(),
        )

        self.assertEqual(
            self.mock_service.get_date_range_report.call_count,
            initial_call_count,
        )

    def test_date_range_over_366_days_is_rejected(self):
        today = QDate.currentDate()

        self.page.start_date_edit.setDate(
            today.addDays(-366)
        )
        self.page.end_date_edit.setDate(today)

        initial_call_count = (
            self.mock_service.get_date_range_report.call_count
        )

        self.page.refresh_data()

        self.assertIsNone(self.page.current_report)

        self.assertIn(
            "cannot exceed 366 days",
            self.page.status_label.text(),
        )

        self.assertEqual(
            self.mock_service.get_date_range_report.call_count,
            initial_call_count,
        )

    # --------------------------------------------------
    # SUMMARY CARD TESTS
    # --------------------------------------------------

    def test_summary_displays_total_days(self):
        labels = self.page.content_widget.findChildren(QLabel)

        label_texts = [
            label.text().strip()
            for label in labels
        ]

        # The summary card uses "Days in report".
        # "Total days" is the label in the data-quality table.
        self.assertIn("Days in report", label_texts)
        self.assertIn("Days with meals", label_texts)
        self.assertIn("Days without meals", label_texts)

        self.assertIn("2", label_texts)
        self.assertIn("0", label_texts)

    def test_summary_displays_report_statistics(self):
        report = self.page.current_report

        self.assertEqual(report["day_count"], 2)
        self.assertEqual(report["days_with_meals"], 2)
        self.assertEqual(report["days_without_meals"], 0)
        self.assertEqual(report["total_logged_food_count"], 3)

    # --------------------------------------------------
    # CALORIE TREND TESTS
    # --------------------------------------------------

    def test_calorie_trend_table_is_displayed(self):
        tables = self.page.content_widget.findChildren(
            QTableWidget
        )

        self.assertEqual(len(tables), 5)

        calorie_table = tables[0]

        self.assertEqual(
            calorie_table.horizontalHeaderItem(0).text(),
            "Date",
        )

        self.assertEqual(calorie_table.rowCount(), 2)

    def test_calorie_values_are_displayed(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[0]

        values = self._table_text(table)

        self.assertIn("2,200 kcal", values)
        self.assertIn("1,800 kcal", values)
        self.assertIn("1,500 kcal", values)
        self.assertIn("81.82 %", values)

    def test_empty_calorie_values_are_unavailable(self):
        result = self._success_result()

        result["calorie_trends"][0].update({
            "status": "no_meals_logged",
            "consumed": None,
            "remaining_or_over": None,
            "percentage_consumed": None,
        })

        self._set_service_result(result)

        table = self.page.content_widget.findChildren(
            QTableWidget
        )[0]

        values = self._table_text(table)

        self.assertIn("Unavailable", values)

        self.assertNotIn("0 kcal", values)

    # --------------------------------------------------
    # NUTRIENT TREND TESTS
    # --------------------------------------------------

    def test_nutrient_table_is_displayed(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[1]

        self.assertEqual(
            table.horizontalHeaderItem(0).text(),
            "Nutrient",
        )

        self.assertEqual(table.rowCount(), 3)

    def test_complete_nutrient_total_is_displayed(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[1]

        values = self._table_text(table)

        self.assertIn("Energy", values)
        self.assertIn("Complete", values)
        self.assertIn("3,300", values)

    def test_energy_chart_is_not_repeated_in_nutrient_trends(self):
        canvases = self.page.content_widget.findChildren(FigureCanvasQTAgg)
        # Calories (1), non-energy nutrients (2), meal distribution (2),
        # and food-group intake (1). Energy remains in the nutrient table.
        self.assertEqual(len(canvases), 6)

        tables = self.page.content_widget.findChildren(QTableWidget)
        nutrient_values = self._table_text(tables[1])
        self.assertIn("Energy", nutrient_values)

    def test_unavailable_nutrient_series_use_compact_state_without_empty_charts(self):
        result = self._success_result()
        for name, data in result["nutrient_trends"].items():
            if name != "Energy":
                data["daily_values"] = [
                    {
                        "date": item["date"],
                        "total": None,
                        "complete": False,
                        "has_logged_foods": True,
                    }
                    for item in self._success_result()["calorie_trends"]
                ]
        result["food_group_trends"] = {
            key: {**data, "total": None, "available": False}
            for key, data in result["food_group_trends"].items()
        }

        self._set_service_result(result)

        canvases = self.page.content_widget.findChildren(FigureCanvasQTAgg)
        # Daily calories and the two meal distribution metrics have data;
        # incomplete nutrient and food-group series use compact text states.
        self.assertEqual(len(canvases), 3)
        labels = [
            label.text()
            for label in self.page.content_widget.findChildren(QLabel)
        ]
        self.assertTrue(any("No complete measurements yet for" in t for t in labels))
        self.assertTrue(any("complete classified measurements" in t for t in labels))

    def test_incomplete_nutrient_total_is_unavailable(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[1]

        values = self._table_text(table)

        self.assertIn("Carbohydrate", values)
        self.assertIn("Incomplete", values)
        self.assertIn("Unavailable", values)
        self.assertIn("180 g", values)

    def test_nutrient_partial_total_is_distinguished(self):
        result = self._success_result()

        result["nutrient_trends"]["Protein"].update({
            "total": None,
            "partial_total": 40,
            "complete": False,
            "missing_food_count": 1,
        })

        self._set_service_result(result)

        table = self.page.content_widget.findChildren(
            QTableWidget
        )[1]

        values = self._table_text(table)

        self.assertIn("Incomplete", values)
        self.assertIn("40 g", values)
        self.assertIn("Unavailable", values)

    # --------------------------------------------------
    # MEAL DISTRIBUTION TESTS
    # --------------------------------------------------

    def test_meal_distribution_table_is_displayed(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[2]

        self.assertEqual(table.rowCount(), 4)

        values = self._table_text(table)

        self.assertIn("Breakfast", values)
        self.assertIn("Lunch", values)
        self.assertIn("Dinner", values)
        self.assertIn("Snack", values)

    def test_meal_distribution_displays_food_counts(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[2]

        values = self._table_text(table)

        self.assertIn("1", values)
        self.assertIn("0", values)

    def test_incomplete_meal_energy_is_unavailable(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[2]

        values = self._table_text(table)

        self.assertIn("Incomplete", values)
        self.assertIn("Unavailable", values)
        self.assertIn("400 kcal", values)

    # --------------------------------------------------
    # FOOD GROUP TESTS
    # --------------------------------------------------

    def test_food_group_table_is_displayed(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[3]

        self.assertEqual(table.rowCount(), 3)

        values = self._table_text(table)

        self.assertIn("Whole Grains", values)
        self.assertIn("Pulses", values)
        self.assertIn("Fruits", values)

    def test_available_food_group_total_is_displayed(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[3]

        values = self._table_text(table)

        self.assertIn("150 g", values)
        self.assertIn("100 g", values)

    def test_unavailable_food_group_total_is_not_zero(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[3]

        values = self._table_text(table)

        self.assertIn("Unavailable", values)

    # --------------------------------------------------
    # DATA QUALITY TESTS
    # --------------------------------------------------

    def test_data_quality_table_is_displayed(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[4]

        self.assertEqual(table.rowCount(), 10)

        values = self._table_text(table)

        self.assertIn("Total days", values)
        self.assertIn("Days with meals", values)
        self.assertIn("Days without meals", values)

    def test_incomplete_nutrient_days_are_displayed(self):
        table = self.page.content_widget.findChildren(
            QTableWidget
        )[4]

        values = self._table_text(table)

        self.assertIn(
            "Incomplete nutrient days",
            values,
        )

        self.assertIn("1", values)

    def test_data_quality_explanation_is_displayed(self):
        labels = self.page.content_widget.findChildren(
            QLabel
        )

        explanations = [
            label.text()
            for label in labels
        ]

        self.assertTrue(
            any(
                "not treated as zero" in text
                for text in explanations
            )
        )

    # --------------------------------------------------
    # AUTHENTICATION AND ACCOUNT ISOLATION
    # --------------------------------------------------

    def test_page_uses_only_authenticated_user_id(self):
        self.mock_service.get_date_range_report.assert_called_with(
            user_id=self.user_id,
            start_date=self.page.start_date_edit.date().toString(
                "yyyy-MM-dd"
            ),
            end_date=self.page.end_date_edit.date().toString(
                "yyyy-MM-dd"
            ),
        )

    def test_expired_session_prevents_report_request(self):
        self.session_manager.logout()

        initial_call_count = (
            self.mock_service.get_date_range_report.call_count
        )

        self.page.refresh_data()

        self.assertIsNone(self.page.current_report)

        self.assertIn(
            "session has expired",
            self.page.status_label.text().lower(),
        )

        self.assertEqual(
            self.mock_service.get_date_range_report.call_count,
            initial_call_count,
        )

    def test_account_switch_prevents_old_page_data_access(self):
        other_user = {
            "user_id": self.user_id + 1000,
            "name": "Another User",
        }

        # SessionManager intentionally rejects a second login
        # while another account is still active.
        self.session_manager.logout()
        self.session_manager.login(other_user)

        initial_call_count = (
            self.mock_service.get_date_range_report.call_count
        )

        self.page.refresh_data()

        self.assertIsNone(self.page.current_report)

        self.assertIn(
            "active account has changed",
            self.page.status_label.text().lower(),
        )

        self.assertEqual(
            self.mock_service.get_date_range_report.call_count,
            initial_call_count,
        )

    # --------------------------------------------------
    # ERROR HANDLING
    # --------------------------------------------------

    def test_service_error_is_handled(self):
        self.mock_service.get_date_range_report.side_effect = (
            RuntimeError("Test reports failure")
        )

        self.page.refresh_data()
        self.app.processEvents()

        self.assertIsNone(self.page.current_report)

        self.assertIn(
            "Test reports failure",
            self.page.status_label.text(),
        )

        self.assertEqual(
            self.page.last_error,
            "Test reports failure",
        )

        self.assertTrue(
            self.page.generate_button.isEnabled()
        )

    def test_service_error_clears_previous_report(self):
        self.assertIsNotNone(self.page.current_report)

        self.mock_service.get_date_range_report.side_effect = (
            RuntimeError("Report unavailable")
        )

        self.page.refresh_data()

        self.assertIsNone(self.page.current_report)

        self.assertEqual(
            self.page.content_layout.count(),
            0,
        )

    def test_successful_refresh_clears_previous_error(self):
        self.mock_service.get_date_range_report.side_effect = (
            RuntimeError("Temporary failure")
        )

        self.page.refresh_data()

        self.assertIsNotNone(self.page.last_error)

        self.mock_service.get_date_range_report.side_effect = None
        self.mock_service.get_date_range_report.return_value = (
            self._success_result()
        )

        self.page.refresh_data()

        self.assertIsNone(self.page.last_error)
        self.assertIsNotNone(self.page.current_report)

    # --------------------------------------------------
    # DISPLAY HELPER TESTS
    # --------------------------------------------------

    def test_display_value_formats_none_as_unavailable(self):
        self.assertEqual(
            self.page._display_value(None),
            "Unavailable",
        )

    def test_display_value_formats_boolean_values(self):
        self.assertEqual(
            self.page._display_value(True),
            "Yes",
        )

        self.assertEqual(
            self.page._display_value(False),
            "No",
        )

    def test_display_value_formats_float_values(self):
        self.assertEqual(
            self.page._display_value(1500.0),
            "1,500",
        )

        self.assertEqual(
            self.page._display_value(81.82, "%"),
            "81.82 %",
        )

    def test_display_value_preserves_partial_value_unit(self):
        self.assertEqual(
            self.page._display_value(180, "g"),
            "180 g",
        )

    def test_date_formatting(self):
        self.assertEqual(
            self.page._format_date("2026-11-12"),
            "12 Nov 2026",
        )

    def test_invalid_date_formatting_is_safe(self):
        self.assertEqual(
            self.page._format_date("invalid"),
            "invalid",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
