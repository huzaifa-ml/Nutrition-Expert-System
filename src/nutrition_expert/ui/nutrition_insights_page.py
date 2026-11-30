"""Detailed, session-scoped daily nutrition insights."""

from datetime import date

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QDateEdit, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget,
)
from matplotlib.figure import Figure

from src.nutrition_expert.services.daily_nutrition_summary_service import (
    DailyNutritionSummaryService,
)
from src.nutrition_expert.ui.theme import COLORS, apply_theme
from src.nutrition_expert.ui.chart_canvas import ScrollableFigureCanvas


class NutritionInsightsPage(QWidget):
    """Shows detailed daily meal and nutrition data from the summary service."""

    MEALS = (("breakfast", "Breakfast"), ("lunch", "Lunch"),
             ("dinner", "Dinner"), ("snack", "Snacks"))
    GROUPS = (
        ("whole_grains_g", "Whole grains"), ("pulses_g", "Pulses"),
        ("fruits_g", "Fruits"), ("vegetables_g", "Vegetables"),
        ("nuts_g", "Nuts and seeds"), ("dairy_g", "Dairy"),
        ("eggs_g", "Eggs"), ("plant_protein_g", "Plant protein"),
    )
    MACROS = (
        ("Protein", ("protein",)),
        ("Carbohydrates", ("carbohydrate", "carbohydrates",
                           "carbohydrate, by difference")),
        ("Fat", ("total lipid (fat)", "total fat", "fat")),
        ("Fiber", ("fiber, total dietary", "dietary fiber", "fiber")),
    )

    def __init__(self, database_manager, session_manager, parent=None):
        super().__init__(parent)
        if database_manager is None or session_manager is None:
            raise ValueError("Database and authenticated session are required.")
        if not session_manager.is_authenticated():
            raise RuntimeError("An authenticated user is required.")
        self.database_manager = database_manager
        self.session_manager = session_manager
        self.user_id = session_manager.get_current_user_id()
        if self.user_id is None:
            raise RuntimeError("The session has no authenticated user ID.")
        self.summary_service = DailyNutritionSummaryService(
            database_manager=database_manager, session_manager=session_manager
        )
        self.setObjectName("nutritionInsightsPage")
        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(2, 4, 2, 12)
        root.setSpacing(16)

        controls = QHBoxLayout()
        label = QLabel("Summary date")
        label.setObjectName("mutedText")
        self.date_selector = QDateEdit()
        self.date_selector.setCalendarPopup(True)
        self.date_selector.setDisplayFormat("ddd, MMM d, yyyy")
        self.date_selector.setDate(QDate.currentDate())
        self.date_selector.setMaximumDate(QDate.currentDate())
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("primaryButton")
        self.refresh_button.clicked.connect(self.refresh_data)
        self.date_selector.dateChanged.connect(self.refresh_data)
        controls.addWidget(label)
        controls.addWidget(self.date_selector)
        controls.addWidget(self.refresh_button)
        controls.addStretch(1)
        root.addLayout(controls)

        self.status = QLabel("Loading daily insights…")
        self.status.setObjectName("mutedText")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        self.calorie_card = self._panel("Daily Calorie Details")
        calorie_layout = self.calorie_card.layout()
        self.calorie_values = QLabel("Target —    ·    Consumed —    ·    Remaining —")
        self.calorie_values.setObjectName("insightValue")
        self.calorie_values.setWordWrap(True)
        self.calorie_note = QLabel("")
        self.calorie_note.setObjectName("mutedText")
        self.calorie_note.setWordWrap(True)
        calorie_layout.addWidget(self.calorie_values)
        calorie_layout.addWidget(self.calorie_note)
        root.addWidget(self.calorie_card)

        self.nutrient_card = self._panel("Nutrient Overview")
        self.nutrient_description = QLabel(
            "Complete totals are shown only when the source data supports them."
        )
        self.nutrient_description.setObjectName("mutedText")
        self.nutrient_description.setWordWrap(True)
        self.nutrient_values = QGridLayout()
        self.nutrient_card.layout().addWidget(self.nutrient_description)
        self.nutrient_card.layout().addLayout(self.nutrient_values)
        root.addWidget(self.nutrient_card)

        self.meals_card = self._panel("Today's Meals")
        self.meal_layout = self.meals_card.layout()
        root.addWidget(self.meals_card)

        self.groups_card = self._panel("Food Group Overview")
        self.group_description = QLabel(
            "Food-group amounts use the database classifications and logged quantities."
        )
        self.group_description.setObjectName("mutedText")
        self.group_description.setWordWrap(True)
        self.group_grid = QGridLayout()
        self.group_status = QLabel("")
        self.group_status.setObjectName("mutedText")
        self.group_status.setWordWrap(True)
        self.groups_card.layout().addWidget(self.group_description)
        self.groups_card.layout().addLayout(self.group_grid)
        self.groups_card.layout().addWidget(self.group_status)
        root.addWidget(self.groups_card)

        charts_panel = self._panel("Additional Nutrition Insights")
        charts_panel.layout().addWidget(QLabel(
            "Charts summarize complete measurements returned by your nutrition summary."
        ))
        charts_grid = QGridLayout()
        self.chart_specs = (
            ("macros", "Macronutrient Intake"),
            ("meals", "Meal Distribution"),
            ("groups", "Food Group Intake"),
        )
        self.charts = {}
        for index, (key, title) in enumerate(self.chart_specs):
            card = self._panel(title)
            figure = Figure(figsize=(5.2, 2.7), dpi=100,
                            facecolor=COLORS["surface"])
            canvas = ScrollableFigureCanvas(figure)
            canvas.setFixedHeight(250)
            canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            axes = figure.add_subplot(111)
            self._style_axes(axes)
            card.layout().addWidget(canvas)
            charts_grid.addWidget(card, index // 2, index % 2)
            self.charts[key] = (figure, canvas, axes)
        charts_panel.layout().addLayout(charts_grid)
        root.addWidget(charts_panel)
        root.addStretch(1)
        apply_theme(self)

    @staticmethod
    def _panel(title):
        panel = QFrame()
        panel.setObjectName("dashboardPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        return panel

    @staticmethod
    def _style_axes(axes):
        axes.set_facecolor(COLORS["card"])
        axes.tick_params(colors=COLORS["secondary_text"], labelsize=9)
        axes.xaxis.label.set_color(COLORS["secondary_text"])
        axes.yaxis.label.set_color(COLORS["secondary_text"])
        axes.grid(axis="y", color=COLORS["border"], alpha=.65)
        axes.set_axisbelow(True)
        for spine in axes.spines.values():
            spine.set_color(COLORS["border"])

    def refresh_data(self, *_args):
        self.refresh_button.setEnabled(False)
        selected = self.date_selector.date().toString("yyyy-MM-dd")
        try:
            summary = self.summary_service.get_daily_summary(
                user_id=self.user_id, meal_date=selected
            )
            if not isinstance(summary, dict):
                raise TypeError("The nutrition summary is unavailable.")
            self._render_summary(summary, selected)
            self.status.setText(f"Nutrition summary for {selected}.")
        except Exception as error:
            self.status.setText(f"Unable to load nutrition insights: {error}")
            self._render_summary({}, selected)
        finally:
            self.refresh_button.setEnabled(True)

    def _render_summary(self, summary, selected):
        progress = summary.get("daily_calorie_progress", {}) or {}
        target = progress.get("daily_target")
        consumed = progress.get("consumed")
        remaining = progress.get("remaining_or_over")
        self.calorie_values.setText(
            f"Target: {self._format(target, 'kcal')}    ·    "
            f"Consumed: {self._format(consumed, 'kcal')}    ·    "
            f"{self._difference(remaining)}"
        )
        self.calorie_note.setText(str(progress.get("message") or
                                       "Calorie details are not available for this date."))

        daily_totals = summary.get("daily_totals", {}) or {}
        normalized = {str(name).casefold(): value for name, value in daily_totals.items()}
        self._clear_layout(self.nutrient_values)
        for index, (label, aliases) in enumerate(self.MACROS):
            nutrient = next((normalized.get(alias) for alias in aliases
                             if normalized.get(alias) is not None), None)
            value = (f"{nutrient.get('total'):,.1f} {nutrient.get('unit', '')}".strip()
                     if isinstance(nutrient, dict) and nutrient.get("complete")
                     and isinstance(nutrient.get("total"), (int, float))
                     else "Incomplete or unavailable")
            item = QFrame()
            item.setObjectName("dashboardStatCard")
            item_layout = QVBoxLayout(item)
            item_layout.setContentsMargins(12, 10, 12, 10)
            name = QLabel(label)
            name.setObjectName("mutedText")
            amount = QLabel(value)
            amount.setObjectName("insightValue")
            amount.setWordWrap(True)
            item_layout.addWidget(name)
            item_layout.addWidget(amount)
            self.nutrient_values.addWidget(item, index // 2, index % 2)

        self._render_meals(summary.get("meal_breakdown", {}) or {})
        self._render_groups(summary.get("food_group_totals", {}) or {},
                            summary.get("food_group_quality", {}) or {})
        self._render_charts(summary)

    def _render_meals(self, meal_breakdown):
        while self.meal_layout.count() > 1:
            item = self.meal_layout.takeAt(1)
            if item.widget():
                item.widget().deleteLater()
        for meal_key, meal_name in self.MEALS:
            meal = meal_breakdown.get(meal_key, {}) or {}
            foods = meal.get("foods", []) or []
            card = QFrame()
            card.setObjectName("dashboardStatCard")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(14, 10, 14, 10)
            title = QLabel(f"{meal_name}  ·  {meal.get('food_count', len(foods))} food(s)")
            title.setObjectName("mealName")
            layout.addWidget(title)
            description = []
            for food in foods:
                name = str(food.get("food_name") or "Food")
                quantity = food.get("quantity_grams")
                amount = f"{quantity:g} g" if isinstance(quantity, (int, float)) else "quantity unavailable"
                description.append(f"{name} — {amount}")
            detail = QLabel("\n".join(description) if description else "No meals logged.")
            detail.setObjectName("mutedText")
            detail.setWordWrap(True)
            layout.addWidget(detail)
            self.meal_layout.addWidget(card)

    def _render_groups(self, groups, quality):
        self._clear_layout(self.group_grid)
        logged_entry_count = quality.get("logged_entry_count", 0)
        has_logged_foods = isinstance(logged_entry_count, int) and logged_entry_count > 0
        for index, (key, label) in enumerate(self.GROUPS):
            data = groups.get(key, {}) or {}
            amount = data.get("total")
            if not has_logged_foods:
                value = "No meals logged"
            elif data.get("available") and isinstance(amount, (int, float)):
                value = f"{amount:,.1f} g"
            else:
                value = "Unavailable"
            cell = QFrame()
            cell.setObjectName("dashboardStatCard")
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(12, 9, 12, 9)
            name = QLabel(label)
            name.setObjectName("mutedText")
            total = QLabel(value)
            total.setObjectName("insightValue")
            cell_layout.addWidget(name)
            cell_layout.addWidget(total)
            self.group_grid.addWidget(cell, index // 4, index % 4)
        if not has_logged_foods:
            status = "No meals are logged for this date. Add meals to calculate food-group amounts."
        elif quality.get("measurements_available"):
            status = "Food-group amounts use the logged quantities and database classifications."
        elif quality.get("unclassified_foods"):
            names = ", ".join(quality["unclassified_foods"])
            status = f"Food-group totals are unavailable because these foods lack a group classification: {names}."
        elif not quality.get("quantities_valid", True):
            status = "Food-group totals are unavailable because one or more serving quantities are invalid."
        elif not quality.get("meal_types_valid", True):
            status = "Food-group totals are unavailable because one or more meal records have an invalid meal type."
        elif not quality.get("food_records_valid", True):
            status = "Food-group totals are unavailable because a logged food record could not be matched."
        else:
            status = "Food-group measurements are incomplete for the logged records."
        self.group_status.setText(status)

    def _render_charts(self, summary):
        for key, _title in self.chart_specs:
            figure, canvas, axes = self.charts[key]
            axes.clear()
            self._style_axes(axes)
            if key == "macros":
                totals = summary.get("daily_totals", {}) or {}
                normalized = {str(name).casefold(): data for name, data in totals.items()}
                labels, values = [], []
                for label, aliases in self.MACROS[:3]:
                    data = next((normalized.get(alias) for alias in aliases
                                 if normalized.get(alias) is not None), None)
                    if (isinstance(data, dict) and data.get("complete") and
                            isinstance(data.get("total"), (int, float)) and data["total"] > 0):
                        labels.append(label)
                        values.append(data["total"])
                if values:
                    axes.bar(labels, values, color=COLORS["accent"], width=.58)
                    axes.set_ylabel("Amount (g)")
                else:
                    self._empty_chart(axes, "No complete macro measurements.")
            elif key == "meals":
                meals = summary.get("meal_breakdown", {}) or {}
                labels = [label for meal, label in self.MEALS]
                values = [((meals.get(meal, {}) or {}).get("food_count", 0)) for meal, _ in self.MEALS]
                if any(isinstance(v, (int, float)) and v > 0 for v in values):
                    axes.bar(labels, values, color=COLORS["accent"], width=.58)
                    axes.set_ylabel("Foods logged")
                else:
                    self._empty_chart(axes, "No meals logged for this date.")
            else:
                groups = summary.get("food_group_totals", {}) or {}
                labels, values = [], []
                for key_name, label in self.GROUPS:
                    data = groups.get(key_name, {}) or {}
                    if data.get("available") and isinstance(data.get("total"), (int, float)) and data["total"] > 0:
                        labels.append(label)
                        values.append(data["total"])
                if values:
                    axes.barh(labels, values, color=COLORS["accent"], height=.58)
                    axes.set_xlabel("Quantity (g)")
                    axes.invert_yaxis()
                else:
                    self._empty_chart(axes, "No verified food-group data.")
            figure.tight_layout(pad=1.1)
            canvas.draw()

    @staticmethod
    def _empty_chart(axes, text):
        axes.text(.5, .5, text, color=COLORS["secondary_text"],
                  ha="center", va="center", transform=axes.transAxes,
                  wrap=True)
        axes.set_xticks([])
        axes.set_yticks([])

    @staticmethod
    def _clear_layout(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    @staticmethod
    def _format(value, unit):
        return f"{value:,.0f} {unit}" if isinstance(value, (int, float)) else "Unavailable"

    @staticmethod
    def _difference(value):
        if not isinstance(value, (int, float)):
            return "Remaining: unavailable"
        if value > 0:
            return f"Remaining: {value:,.0f} kcal"
        if value < 0:
            return f"Over target: {abs(value):,.0f} kcal"
        return "Target reached"
