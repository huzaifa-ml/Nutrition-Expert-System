
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtWidgets import QScrollArea

from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.authentication_service import (
    AuthenticationService,
)
from src.nutrition_expert.ui.recommendations_page import (
    RecommendationsPage,
)


class TestRecommendationsPage(unittest.TestCase):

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
            / "recommendations_test.db"
        )

        self.database = DatabaseManager(database_path)
        self.database.initialize_database()

        self.session_manager = SessionManager()

        self.authentication_service = AuthenticationService(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        self.user_id = self.authentication_service.create_account(
            name="Recommendations Test User",
            username="recommendations_test",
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
            "recommendations_test",
            "SecurePass123",
        )

        self.assertIsNotNone(profile)
        self.session_manager.login(profile)

        self.mock_service_patch = patch(
            "src.nutrition_expert.ui.recommendations_page."
            "FoodRecommendationService"
        )

        self.mock_service_class = self.mock_service_patch.start()

        self.mock_service = (
            self.mock_service_class.return_value
        )

        self.mock_service.get_recommendations.return_value = (
            self._success_result()
        )

        self.page = RecommendationsPage(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

        # Show the parent widget so child visibility can be tested correctly.
        self.page.show()
        self.app.processEvents()

    def tearDown(self):
        if hasattr(self, "page") and self.page is not None:
            self.page.close()
            self.page.deleteLater()
            self.page = None

        self.session_manager.logout()

        self.mock_service_patch.stop()

        self.app.processEvents()
        self.temp_directory.cleanup()

        AuthenticationService.HASH_ITERATIONS = (
            self.original_hash_iterations
        )

    # --------------------------------------------------
    # TEST FIXTURES
    # --------------------------------------------------

    def _success_result(self):
        return {
            "user_id": self.user_id,
            "goal": "maintenance",
            "status": "success",
            "serving_grams": 100,
            "daily_calorie_target_kcal": 2200,
            "candidate_count": 12,
            "recommendation_count": 1,
            "recommendations": [
                {
                    "rank": 1,
                    "food_id": 101,
                    "name": "Test Almonds",
                    "category": "Nuts",
                    "preparation": "Raw",
                    "dietary_type": "vegetarian",
                    "serving_grams": 100,
                    "nutrients": {
                        "Energy": {
                            "amount": 579,
                            "unit": "kcal",
                            "source_id": 1,
                            "known": True,
                        },
                        "Protein": {
                            "amount": None,
                            "unit": "g",
                            "source_id": None,
                            "known": False,
                        },
                    },
                    "explanation": (
                        "This food ranks highly for the selected goal."
                    ),
                }
            ],
            "safety_messages": [
                "Some nutrient values are unavailable."
            ],
            "disclaimer": (
                "These recommendations are informational only."
            ),
        }

    def _set_service_result(self, result):
        self.mock_service.get_recommendations.return_value = result
        self.page.refresh_data()
        self.app.processEvents()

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
            RecommendationsPage(
                database_manager=None,
                session_manager=self.session_manager,
            )

    def test_page_requires_session_manager(self):
        with self.assertRaises(ValueError):
            RecommendationsPage(
                database_manager=self.database,
                session_manager=None,
            )

    def test_page_requires_authenticated_user(self):
        unauthenticated_session = SessionManager()

        with self.assertRaises(RuntimeError):
            RecommendationsPage(
                database_manager=self.database,
                session_manager=unauthenticated_session,
            )

    def test_page_uses_authenticated_user(self):
        self.assertEqual(
            self.page.current_user_id,
            self.session_manager.get_current_user_id(),
        )

    def test_recommendation_service_is_initialized(self):
        self.mock_service_class.assert_called_once_with(
            database_manager=self.database,
            session_manager=self.session_manager,
        )

    # --------------------------------------------------
    # BACKEND REQUEST TESTS
    # --------------------------------------------------

    def test_initial_load_requests_recommendations(self):
        self.mock_service.get_recommendations.assert_called_once_with(
            user_id=self.user_id,
            serving_grams=100,
            limit=10,
        )

    def test_refresh_uses_selected_serving_size_and_limit(self):
        self.page.serving_selector.setCurrentIndex(3)
        self.page.limit_selector.setValue(7)

        self.page.refresh_data()

        self.mock_service.get_recommendations.assert_called_with(
            user_id=self.user_id,
            serving_grams=125,
            limit=7,
        )

    def test_refresh_button_is_enabled_after_loading(self):
        self.assertTrue(
            self.page.generate_button.isEnabled()
        )

    # --------------------------------------------------
    # SUMMARY DISPLAY TESTS
    # --------------------------------------------------

    def test_goal_is_displayed(self):
        self.assertEqual(
            self.page.goal_value.text(),
            "Weight Maintenance",
        )

    def test_calorie_target_is_displayed(self):
        self.assertEqual(
            self.page.calorie_target_value.text(),
            "2,200 kcal",
        )

    def test_candidate_and_recommendation_counts_are_displayed(self):
        self.assertEqual(
            self.page.candidate_count_value.text(),
            "12",
        )

        self.assertEqual(
            self.page.recommendation_count_value.text(),
            "1",
        )

    # --------------------------------------------------
    # RECOMMENDATION DISPLAY TESTS
    # --------------------------------------------------

    def test_successful_recommendation_is_displayed(self):
        self.assertEqual(
            len(self.page.recommendation_cards),
            1,
        )

        self.assertEqual(
            self.page.recommendation_cards[0].objectName(),
            "recommendationPanel",
        )

        self.assertIn(
            "successfully",
            self.page.status_label.text().lower(),
        )

    def test_recommendation_contains_food_name(self):
        card = self.page.recommendation_cards[0]

        labels = card.findChildren(QLabel)

        displayed_text = " ".join(
            label.text()
            for label in labels
        )

        self.assertIn(
            "Test Almonds",
            displayed_text,
        )

    def test_unavailable_nutrient_is_not_displayed_as_zero(self):
        formatted = (
            self.page._format_nutrient_value({
                "amount": None,
                "unit": "g",
                "source_id": None,
                "known": False,
            })
        )

        self.assertEqual(
            formatted,
            "Unavailable",
        )

        self.assertNotEqual(formatted, "0 g")

    def test_known_nutrient_is_displayed_with_unit(self):
        formatted = (
            self.page._format_nutrient_value({
                "amount": 579,
                "unit": "kcal",
                "source_id": 1,
                "known": True,
            })
        )

        self.assertEqual(
            formatted,
            "579 kcal",
        )

    def test_recommendation_explanation_is_displayed(self):
        card = self.page.recommendation_cards[0]

        labels = card.findChildren(QLabel)

        displayed_text = " ".join(
            label.text()
            for label in labels
        )

        self.assertIn(
            "ranks highly",
            displayed_text,
        )

    def test_cards_use_responsive_two_column_grid_without_nested_scroll(self):
        result = self._success_result()
        template = result["recommendations"][0]
        result["recommendations"] = [
            {**template, "rank": rank, "name": f"Test Food {rank}"}
            for rank in range(1, 4)
        ]
        result["recommendation_count"] = 3
        self._set_service_result(result)

        self.page.resize(1000, 900)
        self.app.processEvents()
        positions = [
            self.page.recommendations_layout.getItemPosition(index)
            for index in range(self.page.recommendations_layout.count())
        ]
        self.assertEqual([column for _, column, _, _ in positions], [0, 1, 0])
        self.assertEqual(len(self.page.findChildren(QScrollArea)), 0)

        self.page.resize(700, 900)
        self.app.processEvents()
        positions = [
            self.page.recommendations_layout.getItemPosition(index)
            for index in range(self.page.recommendations_layout.count())
        ]
        self.assertEqual([column for _, column, _, _ in positions], [0, 0, 0])

    # --------------------------------------------------
    # SAFETY AND DATA QUALITY TESTS
    # --------------------------------------------------

    def test_safety_messages_are_displayed(self):
        self.assertTrue(
            self.page.safety_panel.isVisible()
        )

        self.assertIn(
            "Some nutrient values are unavailable.",
            self.page.safety_messages_label.text(),
        )

    def test_safety_panel_is_hidden_when_no_messages_exist(self):
        result = self._success_result()
        result["safety_messages"] = []

        self._set_service_result(result)

        self.assertFalse(
            self.page.safety_panel.isVisible()
        )

    def test_disclaimer_is_displayed(self):
        self.assertEqual(
            self.page.disclaimer_label.text(),
            "These recommendations are informational only.",
        )

    # --------------------------------------------------
    # EMPTY AND RESTRICTED RESULT TESTS
    # --------------------------------------------------

    def test_no_candidates_state(self):
        result = self._success_result()
        result.update({
            "status": "no_candidates",
            "candidate_count": 0,
            "recommendation_count": 0,
            "recommendations": [],
        })

        self._set_service_result(result)

        self.assertEqual(
            len(self.page.recommendation_cards),
            1,
        )

        self.assertIn(
            "No eligible foods",
            self.page.recommendation_cards[0].text(),
        )

        self.assertIn(
            "No eligible foods",
            self.page.status_label.text(),
        )

    def test_insufficient_nutrient_data_state(self):
        result = self._success_result()
        result.update({
            "status": "insufficient_nutrient_data",
            "recommendation_count": 0,
            "recommendations": [],
        })

        self._set_service_result(result)

        self.assertIn(
            "insufficient",
            self.page.status_label.text().lower(),
        )

        self.assertIn(
            "not enough verified nutrient information",
            self.page.recommendation_cards[0].text().lower(),
        )

    def test_underweight_goal_restriction_state(self):
        result = self._success_result()
        result.update({
            "goal": "weight_loss",
            "status": "goal_restricted",
            "candidate_count": 12,
            "recommendation_count": 0,
            "recommendations": [],
            "safety_messages": [
                "Weight-loss recommendations are restricted."
            ],
        })

        self._set_service_result(result)

        self.assertEqual(
            self.page.goal_value.text(),
            "Gradual Weight Loss",
        )

        self.assertIn(
            "restricted",
            self.page.status_label.text().lower(),
        )

        self.assertIn(
            "restricted",
            self.page.recommendation_cards[0].text().lower(),
        )

        self.assertIn(
            "Weight-loss recommendations are restricted.",
            self.page.safety_messages_label.text(),
        )

    # --------------------------------------------------
    # ERROR HANDLING TESTS
    # --------------------------------------------------

    def test_service_error_is_displayed(self):
        self.mock_service.get_recommendations.side_effect = (
            RuntimeError("Test recommendation failure")
        )

        self.page.refresh_data()
        self.app.processEvents()

        self.assertIsNone(
            self.page.current_result
        )

        self.assertIn(
            "Test recommendation failure",
            self.page.status_label.text(),
        )

        self.assertEqual(
            self.page.recommendation_cards,
            [],
        )

        self.assertTrue(
            self.page.generate_button.isEnabled()
        )

    def test_invalid_service_result_is_handled(self):
        self.mock_service.get_recommendations.return_value = None

        self.page.refresh_data()
        self.app.processEvents()

        self.assertIsNone(
            self.page.current_result
        )

        self.assertIn(
            "invalid result",
            self.page.status_label.text().lower(),
        )

    # --------------------------------------------------
    # DISPLAY HELPER TESTS
    # --------------------------------------------------

    def test_unknown_nutrient_value_is_unavailable(self):
        self.assertEqual(
            self.page._format_nutrient_value(None),
            "Unavailable",
        )

    def test_unknown_numeric_values_are_unavailable(self):
        invalid_values = [
            float("nan"),
            float("inf"),
            float("-inf"),
            True,
            "100",
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                formatted = (
                    self.page._format_nutrient_value({
                        "amount": value,
                        "unit": "g",
                        "known": True,
                    })
                )

                self.assertEqual(
                    formatted,
                    "Unavailable",
                )

    def test_explanation_list_is_formatted(self):
        formatted = self.page._format_explanation([
            "High protein content",
            "Suitable energy density",
        ])

        self.assertIn(
            "High protein content",
            formatted,
        )

        self.assertIn(
            "Suitable energy density",
            formatted,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
