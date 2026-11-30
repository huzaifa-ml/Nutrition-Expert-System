import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QScrollArea, QVBoxLayout, QWidget
from matplotlib.figure import Figure

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.authentication_service import AuthenticationService
from src.nutrition_expert.ui.chart_canvas import ScrollableFigureCanvas
from src.nutrition_expert.ui.dashboard_page import DashboardPage
from src.nutrition_expert.ui.nutrition_insights_page import NutritionInsightsPage


class InMemorySession:
    """Test session that never reads or writes the user's QSettings session."""

    def __init__(self, user_id, name):
        self.user = {"user_id": user_id, "name": name}

    def is_authenticated(self):
        return True

    def get_current_user(self):
        return dict(self.user)

    def get_current_user_id(self):
        return self.user["user_id"]

    def authorize_user(self, user_id):
        if user_id != self.user["user_id"]:
            raise PermissionError("Wrong test user")
        return user_id


class TestDashboardAndInsightsPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = DatabaseManager(Path(self.temp.name) / "ui_test.db")
        self.database.initialize_database()
        self.auth = AuthenticationService(self.database)
        self.auth.HASH_ITERATIONS = 1000
        self.user_id = self.auth.create_account(
            name="Phase One Test User", username="phase_one_test", age=29,
            sex="female", height_cm=165, weight_kg=62,
            activity_level="moderate", goal="maintenance",
            password="SecurePass123", security_answers={
                "first_school": "North", "first_pet": "Milo",
                "birth_city": "Lahore",
            },
        )
        self.session = InMemorySession(self.user_id, "Phase One Test User")
        self.summary = self._summary()

        from unittest.mock import patch
        self.dashboard_patch = patch(
            "src.nutrition_expert.ui.dashboard_page.DailyNutritionSummaryService"
        )
        self.insights_patch = patch(
            "src.nutrition_expert.ui.nutrition_insights_page.DailyNutritionSummaryService"
        )
        self.dashboard_service_class = self.dashboard_patch.start()
        self.insights_service_class = self.insights_patch.start()
        self.dashboard_service_class.return_value.get_daily_summary.return_value = self.summary
        self.insights_service_class.return_value.get_daily_summary.return_value = self.summary

        self.dashboard = DashboardPage(self.database, self.session)
        self.insights = NutritionInsightsPage(self.database, self.session)
        self.dashboard.show()
        self.insights.show()
        self.app.processEvents()

    def tearDown(self):
        self.dashboard.close()
        self.insights.close()
        self.dashboard_patch.stop()
        self.insights_patch.stop()
        self.app.processEvents()
        self.temp.cleanup()

    def _summary(self):
        return {
            "user_id": self.user_id,
            "meal_date": "2026-11-20",
            "food_count": 2,
            "daily_calorie_progress": {
                "status": "calculated", "daily_target": 2200,
                "consumed": 1500, "remaining_or_over": 700,
                "percentage_consumed": 68.18,
                "message": "Calories remaining to reach the daily target.",
            },
            "daily_totals": {
                "Energy": {"unit": "kcal", "total": 1500, "complete": True},
                "Protein": {"unit": "g", "total": 75, "complete": True},
                "Carbohydrate, by difference": {
                    "unit": "g", "total": 180, "complete": True,
                },
                "Total lipid (fat)": {"unit": "g", "total": 50, "complete": True},
                "Fiber, total dietary": {"unit": "g", "total": 20, "complete": False},
            },
            "meal_breakdown": {
                "breakfast": {"food_count": 1, "foods": [{
                    "food_name": "Oats", "quantity_grams": 100,
                }]},
                "lunch": {"food_count": 1, "foods": [{
                    "food_name": "Lentils", "quantity_grams": 150,
                }]},
                "dinner": {"food_count": 0, "foods": []},
                "snack": {"food_count": 0, "foods": []},
            },
            "food_group_totals": {
                "whole_grains_g": {"total": 100, "unit": "g", "available": True},
                "pulses_g": {"total": 150, "unit": "g", "available": True},
                "fruits_g": {"total": 0, "unit": "g", "available": True},
                "vegetables_g": {"total": 0, "unit": "g", "available": True},
                "nuts_g": {"total": 0, "unit": "g", "available": True},
                "dairy_g": {"total": 0, "unit": "g", "available": True},
                "eggs_g": {"total": 0, "unit": "g", "available": True},
                "plant_protein_g": {"total": 150, "unit": "g", "available": True},
            },
            "food_group_quality": {
                "classification_complete": True, "measurements_available": True,
            },
        }

    def test_dashboard_keeps_four_at_a_glance_cards_and_primary_charts(self):
        self.assertEqual(len(self.dashboard.stat_cards), 4)
        self.assertEqual(self.dashboard.stat_cards["calories"]["value"].text(), "1,500")
        self.assertAlmostEqual(self.dashboard.progress_ring.percentage, 68.18)
        self.assertEqual(len(self.dashboard.chart_canvases), 0)
        self.assertTrue(self.dashboard.weekly_canvas.isVisible())
        self.assertFalse(hasattr(self.dashboard, "sidebar_toggle_button"))

    def test_dashboard_removes_health_tip_and_reduces_metric_icons(self):
        self.assertIsNone(self.dashboard.findChild(QWidget, "dashboardHealthTip"))
        for card in self.dashboard.stat_cards.values():
            self.assertEqual(card["icon"].size().width(), 46)
            svg_icon = card["icon"].findChild(QWidget)
            self.assertIsNotNone(svg_icon)
            self.assertEqual(svg_icon.size().width(), 24)

    def test_dashboard_reflows_without_horizontal_scrolling(self):
        from PySide6.QtWidgets import QScrollArea

        self.dashboard.resize(1024, 680)
        self.app.processEvents()
        positions = [
            self.dashboard.stats_grid.getItemPosition(i)
            for i in range(self.dashboard.stats_grid.count())
        ]
        self.assertEqual([column for _, column, _, _ in positions], [0, 1, 0, 1])
        self.assertEqual(self.dashboard.charts_grid.count(), 2)
        scroll_area = self.dashboard.findChild(QScrollArea, "dashboardScrollArea")
        self.assertIsNotNone(scroll_area)
        self.assertEqual(
            scroll_area.horizontalScrollBarPolicy(),
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )

    def test_dashboard_refresh_and_date_selection_still_reload_data(self):
        summary_service = self.dashboard.summary_service
        initial_calls = summary_service.get_daily_summary.call_count
        self.dashboard.refresh_button.click()
        self.assertEqual(
            summary_service.get_daily_summary.call_count,
            initial_calls + 1,
        )

        selected_date = QDate.currentDate().addDays(-1)
        calls_before_date_change = summary_service.get_daily_summary.call_count
        self.dashboard.date_selector.setDate(selected_date)
        date_calls = summary_service.get_daily_summary.call_args_list[
            calls_before_date_change:
        ]
        self.assertTrue(
            any(
                call.kwargs["meal_date"] == selected_date.toString("yyyy-MM-dd")
                for call in date_calls
            )
        )
        self.assertGreater(len(self.dashboard.weekly_summaries), 0)

    def test_insights_contains_meal_categories_food_groups_and_nutrients(self):
        labels = [label.text() for label in self.insights.findChildren(QWidget)
                  if hasattr(label, "text")]
        self.assertTrue(any("Breakfast" in text for text in labels))
        self.assertTrue(any("Lentils" in text for text in labels))
        self.assertTrue(any("Whole grains" in text for text in labels))
        self.assertTrue(any("75.0 g" in text for text in labels))
        self.assertTrue(any("Incomplete or unavailable" in text for text in labels))

    def test_chart_wheel_is_forwarded_to_scroll_area(self):
        scroll = QScrollArea()
        content = QWidget()
        content.setMinimumSize(250, 1200)
        layout = QVBoxLayout(content)
        canvas = ScrollableFigureCanvas(Figure(figsize=(4, 2)))
        canvas.setFixedHeight(220)
        layout.addWidget(canvas)
        scroll.setWidgetResizable(False)
        scroll.setWidget(content)
        scroll.resize(260, 300)
        scroll.show()
        self.app.processEvents()
        before = scroll.verticalScrollBar().value()
        event = QWheelEvent(
            QPointF(10, 10), QPointF(10, 10), QPoint(0, 0), QPoint(0, -120),
            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.ScrollUpdate, False,
        )
        canvas.wheelEvent(event)
        self.assertGreater(scroll.verticalScrollBar().value(), before)
        scroll.close()

    def _group_value_labels(self):
        values = []
        for row in range(2):
            for column in range(4):
                cell = self.insights.group_grid.itemAtPosition(row, column).widget()
                values.append(cell.layout().itemAt(1).widget().text())
        return values

    def test_insights_distinguishes_zero_group_amounts(self):
        groups = {
            key: {"total": 0.0, "unit": "g", "available": True}
            for key, _label in self.insights.GROUPS
        }
        self.insights._render_groups(groups, {
            "logged_entry_count": 1,
            "measurements_available": True,
        })

        self.assertEqual(self._group_value_labels(), ["0.0 g"] * 8)
        self.assertIn("logged quantities", self.insights.group_status.text())

    def test_insights_distinguishes_no_meals_and_unclassified_foods(self):
        groups = {
            key: {"total": None, "unit": "g", "available": False}
            for key, _label in self.insights.GROUPS
        }
        self.insights._render_groups(groups, {
            "logged_entry_count": 0,
            "measurements_available": False,
        })
        self.assertEqual(self._group_value_labels(), ["No meals logged"] * 8)

        self.insights._render_groups(groups, {
            "logged_entry_count": 2,
            "measurements_available": False,
            "unclassified_foods": ["Mystery food"],
        })
        self.assertEqual(self._group_value_labels(), ["Unavailable"] * 8)
        self.assertIn("Mystery food", self.insights.group_status.text())


if __name__ == "__main__":
    unittest.main()
