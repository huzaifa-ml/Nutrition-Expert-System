
import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.nutrition_expert.services.food_recommendation_service import (
    FoodRecommendationService,
)


from src.nutrition_expert.ui.theme import apply_theme

class RecommendationsPage(QWidget):
    """
    Displays personalized food recommendations from the recommendation
    service for the currently authenticated user.

    The UI does not perform nutrition calculations, food filtering,
    halal verification, allergy filtering, or recommendation ranking.
    Those responsibilities remain in the backend services.
    """

    STATUS_MESSAGES = {
        "success": "Recommendations generated successfully.",
        "no_candidates": (
            "No eligible foods were found for your current profile "
            "and dietary restrictions."
        ),
        "insufficient_nutrient_data": (
            "Eligible foods were found, but there is insufficient "
            "verified nutrient information to generate recommendations."
        ),
        "goal_restricted": (
            "Recommendations for this goal are restricted by the "
            "nutrition safety assessment."
        ),
    }

    GOAL_LABELS = {
        "maintenance": "Weight Maintenance",
        "weight_gain": "Healthy Weight Gain",
        "weight_loss": "Gradual Weight Loss",
        "sports_nutrition": "Sports Nutrition",
    }

    def __init__(
        self,
        database_manager,
        session_manager,
        parent=None,
    ):
        super().__init__(parent)

        if database_manager is None:
            raise ValueError(
                "A valid database manager is required."
            )

        if session_manager is None:
            raise ValueError(
                "A valid session manager is required."
            )

        if not session_manager.is_authenticated():
            raise RuntimeError(
                "An authenticated user is required to view recommendations."
            )

        self.database_manager = database_manager
        self.session_manager = session_manager

        self.current_user_id = (
            self.session_manager.get_current_user_id()
        )

        if self.current_user_id is None:
            raise RuntimeError(
                "The authenticated session does not contain a valid user ID."
            )

        self.recommendation_service = FoodRecommendationService(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )

        self.current_result = None
        self.recommendation_cards = []
        self.last_error = None

        self._build_ui()

        # Load recommendations for the authenticated user on page creation.
        self.refresh_data()

    # --------------------------------------------------
    # UI CONSTRUCTION
    # --------------------------------------------------

    def _build_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(28, 24, 28, 24)
        root_layout.setSpacing(16)

        self._build_header(root_layout)
        self._build_controls(root_layout)
        self._build_summary_panel(root_layout)
        self._build_safety_panel(root_layout)
        self._build_recommendations_section(root_layout)
        self._build_disclaimer(root_layout)

        apply_theme(self)

    def _build_header(self, root_layout):
        header = QHBoxLayout()
        copy = QVBoxLayout()
        title = QLabel("Food Recommendations")
        title.setObjectName("pageTitle")

        subtitle = QLabel(
            "Personalized food suggestions based on your nutrition goals "
            "and dietary requirements."
        )
        subtitle.setObjectName("mutedText")
        subtitle.setWordWrap(True)

        copy.addWidget(title)
        copy.addWidget(subtitle)
        root_layout.addLayout(copy)

    def _build_controls(self, root_layout):
        panel = QFrame()
        panel.setObjectName("recommendationPanel")

        layout = QHBoxLayout(panel)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(14)

        serving_label = QLabel("Serving size")

        self.serving_selector = QComboBox()
        self.serving_selector.setObjectName("servingSelector")

        for grams in (50, 75, 100, 125, 150, 200, 250):
            self.serving_selector.addItem(
                f"{grams} g",
                grams,
            )

        self.serving_selector.setCurrentIndex(2)

        limit_label = QLabel("Number of foods")

        self.limit_selector = QSpinBox()
        self.limit_selector.setObjectName("limitSelector")
        self.limit_selector.setRange(1, 100)
        self.limit_selector.setValue(10)

        self.generate_button = QPushButton(
            "Generate Recommendations"
        )
        self.generate_button.setObjectName("generateButton")
        self.generate_button.clicked.connect(
            self.refresh_data
        )

        layout.addWidget(serving_label)
        layout.addWidget(self.serving_selector)
        layout.addSpacing(8)
        layout.addWidget(limit_label)
        layout.addWidget(self.limit_selector)
        layout.addStretch()
        layout.addWidget(self.generate_button)

        root_layout.addWidget(panel)

    def _build_summary_panel(self, root_layout):
        panel = QFrame()
        panel.setObjectName("recommendationPanel")

        layout = QGridLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setHorizontalSpacing(24)
        layout.setVerticalSpacing(8)

        self.goal_value = self._create_summary_value(
            "Not available"
        )

        self.calorie_target_value = self._create_summary_value(
            "Not available"
        )

        self.candidate_count_value = self._create_summary_value(
            "0"
        )

        self.recommendation_count_value = (
            self._create_summary_value("0")
        )

        summary_items = [
            ("Current Goal", self.goal_value, 0, 0),
            (
                "Daily Calorie Target",
                self.calorie_target_value,
                0,
                1,
            ),
            (
                "Eligible Foods",
                self.candidate_count_value,
                1,
                0,
            ),
            (
                "Recommendations",
                self.recommendation_count_value,
                1,
                1,
            ),
        ]

        for label_text, value_label, row, column in summary_items:
            item_layout = QVBoxLayout()

            label = QLabel(label_text)
            label.setObjectName("mutedText")

            item_layout.addWidget(label)
            item_layout.addWidget(value_label)

            layout.addLayout(
                item_layout,
                row,
                column,
            )

        root_layout.addWidget(panel)

    def _build_safety_panel(self, root_layout):
        self.safety_panel = QFrame()
        self.safety_panel.setObjectName("recommendationPanel")

        layout = QVBoxLayout(self.safety_panel)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)

        title = QLabel("Safety and Data Quality")
        title.setObjectName("sectionTitle")

        self.safety_messages_label = QLabel("")
        self.safety_messages_label.setObjectName("safetyText")
        self.safety_messages_label.setWordWrap(True)
        self.safety_messages_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse
        )

        layout.addWidget(title)
        layout.addWidget(self.safety_messages_label)

        self.safety_panel.hide()

        root_layout.addWidget(self.safety_panel)

    def _build_recommendations_section(self, root_layout):
        heading_layout = QHBoxLayout()

        heading = QLabel("Recommended Foods")
        heading.setObjectName("sectionTitle")

        self.status_label = QLabel(
            "Preparing recommendations..."
        )
        self.status_label.setObjectName("mutedText")
        self.status_label.setWordWrap(True)

        heading_layout.addWidget(heading)
        heading_layout.addStretch()

        root_layout.addLayout(heading_layout)
        root_layout.addWidget(self.status_label)

        self.recommendations_container = QWidget()
        self.recommendations_container.setMinimumWidth(0)
        self.recommendations_container.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Preferred
        )
        self.recommendations_layout = QGridLayout(self.recommendations_container)
        self.recommendations_layout.setContentsMargins(
            0, 0, 0, 0
        )
        self.recommendations_layout.setHorizontalSpacing(14)
        self.recommendations_layout.setVerticalSpacing(14)
        root_layout.addWidget(self.recommendations_container, 1)

    def _build_disclaimer(self, root_layout):
        self.disclaimer_label = QLabel(
            "Nutrition recommendations are informational and do not "
            "replace advice from a qualified healthcare professional."
        )
        self.disclaimer_label.setObjectName("disclaimerText")
        self.disclaimer_label.setWordWrap(True)

        root_layout.addWidget(self.disclaimer_label)

    # --------------------------------------------------
    # SUMMARY COMPONENTS
    # --------------------------------------------------

    @staticmethod
    def _create_summary_value(initial_text):
        label = QLabel(initial_text)
        label.setObjectName("summaryValue")
        label.setWordWrap(True)
        return label

    # --------------------------------------------------
    # RECOMMENDATION LOADING
    # --------------------------------------------------

    def refresh_data(self):
        """
        Request fresh recommendations from the backend service.

        The authenticated user ID is captured from the active session.
        The GUI does not apply its own food filtering or ranking.
        """

        self.generate_button.setEnabled(False)
        self.status_label.setText(
            "Generating recommendations..."
        )

        self.last_error = None

        try:
            serving_grams = self.serving_selector.currentData()
            limit = self.limit_selector.value()

            result = self.recommendation_service.get_recommendations(
                user_id=self.current_user_id,
                serving_grams=serving_grams,
                limit=limit,
            )

            if not isinstance(result, dict):
                raise TypeError(
                    "The recommendation service returned an invalid result."
                )

            self.current_result = result

            self._update_summary(result)
            self._update_safety_messages(result)
            self._update_disclaimer(result)
            self._render_recommendations(result)

            status = result.get("status", "unknown")

            self.status_label.setText(
                self.STATUS_MESSAGES.get(
                    status,
                    "The recommendation service returned an "
                    "unrecognized result status.",
                )
            )

        except Exception as error:
            self.current_result = None
            self.last_error = str(error)

            self._clear_recommendation_cards()
            self._reset_summary()

            self._update_safety_messages({
                "safety_messages": [],
            })

            self.status_label.setText(
                f"Unable to generate recommendations: {error}"
            )

        finally:
            self.generate_button.setEnabled(True)

    # --------------------------------------------------
    # SUMMARY AND SAFETY DISPLAY
    # --------------------------------------------------

    def _update_summary(self, result):
        goal = result.get("goal")

        self.goal_value.setText(
            self.GOAL_LABELS.get(
                goal,
                str(goal).replace("_", " ").title()
                if goal
                else "Not available",
            )
        )

        calorie_target = result.get(
            "daily_calorie_target_kcal"
        )

        if self._is_valid_number(calorie_target):
            self.calorie_target_value.setText(
                f"{calorie_target:,.0f} kcal"
            )
        else:
            self.calorie_target_value.setText(
                "Not available"
            )

        candidate_count = result.get(
            "candidate_count",
            0,
        )

        recommendation_count = result.get(
            "recommendation_count",
            0,
        )

        self.candidate_count_value.setText(
            str(candidate_count)
        )

        self.recommendation_count_value.setText(
            str(recommendation_count)
        )

    def _reset_summary(self):
        self.goal_value.setText("Not available")
        self.calorie_target_value.setText("Not available")
        self.candidate_count_value.setText("0")
        self.recommendation_count_value.setText("0")

    def _update_safety_messages(self, result):
        messages = result.get("safety_messages", [])

        if isinstance(messages, str):
            messages = [messages]

        if not isinstance(messages, (list, tuple)):
            messages = [
                "Safety information could not be displayed."
            ]

        valid_messages = [
            (
                str(message.get("message", "")).strip()
                if isinstance(message, dict)
                else str(message).strip()
            )
            for message in messages
            if message is not None and (
                str(message.get("message", "")).strip()
                if isinstance(message, dict)
                else str(message).strip()
            )
        ]

        if not valid_messages:
            self.safety_messages_label.setText("")
            self.safety_panel.hide()
            return

        self.safety_messages_label.setText(
            "\n\n".join(
                f"• {message}"
                for message in valid_messages
            )
        )

        self.safety_panel.show()

    def _update_disclaimer(self, result):
        disclaimer = result.get("disclaimer")

        if disclaimer and str(disclaimer).strip():
            self.disclaimer_label.setText(
                str(disclaimer).strip()
            )

    # --------------------------------------------------
    # RECOMMENDATION CARDS
    # --------------------------------------------------

    def _render_recommendations(self, result):
        self._clear_recommendation_cards()

        recommendations = result.get(
            "recommendations",
            [],
        )

        if not isinstance(recommendations, list):
            recommendations = []

        if not recommendations:
            empty_label = QLabel(
                self._get_empty_state_message(result)
            )
            empty_label.setObjectName("mutedText")
            empty_label.setAlignment(Qt.AlignCenter)
            empty_label.setWordWrap(True)
            empty_label.setMinimumHeight(100)

            self.recommendation_cards.append(empty_label)
            self._arrange_recommendation_cards()
            return

        for recommendation in recommendations:
            card = self._create_recommendation_card(
                recommendation
            )

            self.recommendation_cards.append(card)

        self._arrange_recommendation_cards()

    def _arrange_recommendation_cards(self):
        while self.recommendations_layout.count():
            self.recommendations_layout.takeAt(0)

        columns = 2 if self.width() >= 840 else 1
        for index, card in enumerate(self.recommendation_cards):
            card.setMinimumWidth(0)
            self.recommendations_layout.addWidget(
                card,
                index // columns,
                index % columns,
            )

        self.recommendations_layout.setColumnStretch(0, 1)
        self.recommendations_layout.setColumnStretch(1, 1 if columns == 2 else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "recommendations_layout"):
            self._arrange_recommendation_cards()

    def _create_recommendation_card(self, recommendation):
        card = QFrame()
        card.setObjectName("recommendationPanel")
        card.setMinimumWidth(0)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        # Food name and ranking.
        header = QHBoxLayout()

        rank = recommendation.get("rank", "?")

        rank_label = QLabel(f"#{rank}")
        rank_label.setObjectName("recommendationRank")
        rank_label.setAlignment(Qt.AlignCenter)
        rank_label.setFixedSize(36, 30)

        name = recommendation.get(
            "name",
            "Unnamed food",
        )

        name_label = QLabel(str(name))
        name_label.setObjectName("recommendationName")
        name_label.setWordWrap(True)

        header.addWidget(rank_label)
        header.addWidget(name_label, 1)

        layout.addLayout(header)

        # Food metadata.
        category = recommendation.get(
            "category",
            "Not specified",
        )

        dietary_type = recommendation.get(
            "dietary_type",
            "Not specified",
        )

        preparation = recommendation.get(
            "preparation",
            "Not specified",
        )

        serving_grams = recommendation.get(
            "serving_grams"
        )

        if self._is_valid_number(serving_grams):
            serving_text = f"{serving_grams:g} g"
        else:
            serving_text = "Not available"

        metadata = QLabel(
            f"Category: {category}   |   "
            f"Type: {dietary_type}   |   "
            f"Serving: {serving_text}"
        )
        metadata.setObjectName("mutedText")
        metadata.setWordWrap(True)

        layout.addWidget(metadata)

        if preparation:
            preparation_label = QLabel(
                f"Preparation: {preparation}"
            )
            preparation_label.setObjectName("mutedText")
            preparation_label.setWordWrap(True)
            layout.addWidget(preparation_label)

        # Explainable ranking.
        explanation = recommendation.get("explanation")

        if explanation:
            explanation_title = QLabel(
                "Why this food was recommended"
            )
            explanation_title.setObjectName("sectionTitle")

            explanation_label = QLabel(
                self._format_explanation(explanation)
            )
            explanation_label.setWordWrap(True)
            explanation_label.setTextInteractionFlags(
                Qt.TextSelectableByMouse
            )

            layout.addWidget(explanation_title)
            layout.addWidget(explanation_label)

        # Nutrient information.
        nutrients = recommendation.get("nutrients", {})

        if isinstance(nutrients, dict) and nutrients:
            nutrient_title = QLabel(
                "Nutritional Information"
            )
            nutrient_title.setObjectName("sectionTitle")

            layout.addWidget(nutrient_title)

            nutrient_grid = QGridLayout()
            nutrient_grid.setHorizontalSpacing(18)
            nutrient_grid.setVerticalSpacing(8)

            for index, (nutrient_name, nutrient_data) in enumerate(
                nutrients.items()
            ):
                row = index // 3
                column = index % 3

                nutrient_item = self._create_nutrient_item(
                    nutrient_name,
                    nutrient_data,
                )

                nutrient_grid.addWidget(
                    nutrient_item,
                    row,
                    column,
                )

            layout.addLayout(nutrient_grid)

        return card

    def _create_nutrient_item(
        self,
        nutrient_name,
        nutrient_data,
    ):
        item = QFrame()
        item.setObjectName("recommendationMetric")
        layout = QVBoxLayout(item)
        layout.setContentsMargins(9, 7, 9, 7)
        layout.setSpacing(2)

        name_label = QLabel(str(nutrient_name))
        name_label.setObjectName("mutedText")
        name_label.setWordWrap(True)

        value_label = QLabel(
            self._format_nutrient_value(nutrient_data)
        )
        value_label.setObjectName("nutrientValue")
        value_label.setWordWrap(True)

        layout.addWidget(name_label)
        layout.addWidget(value_label)

        return item

    # --------------------------------------------------
    # DISPLAY HELPERS
    # --------------------------------------------------

    def _clear_recommendation_cards(self):
        self.recommendation_cards.clear()

        while self.recommendations_layout.count():
            item = self.recommendations_layout.takeAt(0)

            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        self.recommendations_layout.setColumnStretch(0, 1)
        self.recommendations_layout.setColumnStretch(1, 0)

    @staticmethod
    def _clear_layout(layout):
        while layout.count():
            item = layout.takeAt(0)

            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

            child_layout = item.layout()

            if child_layout is not None:
                RecommendationsPage._clear_layout(
                    child_layout
                )

    @staticmethod
    def _format_nutrient_value(nutrient_data):
        if not isinstance(nutrient_data, dict):
            return "Unavailable"

        amount = nutrient_data.get("amount")
        unit = nutrient_data.get("unit")
        known = nutrient_data.get("known", False)

        if not known or amount is None:
            return "Unavailable"

        if not RecommendationsPage._is_valid_number(amount):
            return "Unavailable"

        if isinstance(amount, float):
            amount_text = f"{amount:.2f}".rstrip("0").rstrip(".")
        else:
            amount_text = str(amount)

        if unit:
            return f"{amount_text} {unit}"

        return amount_text

    @staticmethod
    def _format_explanation(explanation):
        if isinstance(explanation, str):
            return explanation

        if isinstance(explanation, (list, tuple)):
            return "\n".join(
                f"• {item}"
                for item in explanation
            )

        if isinstance(explanation, dict):
            return "\n".join(
                f"• {key.replace('_', ' ').title()}: {value}"
                for key, value in explanation.items()
            )

        return str(explanation)

    @staticmethod
    def _is_valid_number(value):
        if isinstance(value, bool):
            return False

        if not isinstance(value, (int, float)):
            return False

        return math.isfinite(value)

    def _get_empty_state_message(self, result):
        status = result.get("status")

        if status == "goal_restricted":
            return (
                "Recommendations are unavailable because the "
                "selected goal is restricted by the safety assessment."
            )

        if status == "no_candidates":
            return (
                "No eligible foods are currently available after "
                "applying your dietary and safety restrictions."
            )

        if status == "insufficient_nutrient_data":
            return (
                "There is not enough verified nutrient information "
                "to display suitable recommendations."
            )

        return (
            "No recommendations are currently available."
        )
