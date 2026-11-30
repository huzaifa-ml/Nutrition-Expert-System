
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.nutrition_expert.services.daily_nutrition_summary_service import (
    DailyNutritionSummaryService,
)
from src.nutrition_expert.services.food_catalog_service import (
    FoodCatalogService,
)
from src.nutrition_expert.services.meal_log_service import (
    MealLogService,
)
from src.nutrition_expert.ui.notifications import NotificationDialog


from src.nutrition_expert.ui.theme import apply_theme

class MealEntryDialog(QDialog):
    """Dialog for adding or editing a meal entry."""

    def __init__(
        self,
        foods,
        meal_types,
        existing_meal=None,
        parent=None,
    ):
        super().__init__(parent)

        self.existing_meal = existing_meal
        self.foods = foods

        title = "Edit Meal Entry" if existing_meal else "Add Meal Entry"
        self.setWindowTitle(title)
        self.setMinimumWidth(440)

        self._build_ui(meal_types)
        self._apply_styles()

    def _build_ui(self, meal_types):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        title = QLabel(
            "Edit Meal Entry"
            if self.existing_meal
            else "Add Food to Your Meal"
        )
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        description = QLabel(
            "Choose a food, meal category and serving quantity."
        )
        description.setObjectName("mutedText")
        description.setWordWrap(True)
        layout.addWidget(description)

        form = QFormLayout()
        form.setSpacing(14)

        self.food_filter = QComboBox()
        self.food_filter.setEditable(True)
        self.food_filter.setInsertPolicy(
            QComboBox.InsertPolicy.NoInsert
        )
        self.food_filter.setMaxVisibleItems(12)

        for food in self.foods:
            name = food.get("name") or "Unknown Food"
            category = food.get("category") or "Uncategorized"

            display = f"{name} ({category})"
            self.food_filter.addItem(
                display,
                food.get("food_id"),
            )

        self.food_filter.setCurrentIndex(0)

        self.meal_type_filter = QComboBox()

        for meal_type in meal_types:
            self.meal_type_filter.addItem(
                meal_type.title(),
                meal_type,
            )

        self.quantity_input = QDoubleSpinBox()
        self.quantity_input.setRange(0.1, 100000.0)
        self.quantity_input.setDecimals(1)
        self.quantity_input.setSingleStep(10.0)
        self.quantity_input.setSuffix(" g")
        self.quantity_input.setValue(100.0)

        form.addRow("Food:", self.food_filter)
        form.addRow("Meal category:", self.meal_type_filter)
        form.addRow("Quantity:", self.quantity_input)

        layout.addLayout(form)

        if self.existing_meal:
            self._select_existing_values()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

    def _select_existing_values(self):
        food_id = self.existing_meal.get("food_id")

        index = self.food_filter.findData(food_id)

        if index >= 0:
            self.food_filter.setCurrentIndex(index)

        meal_type = self.existing_meal.get("meal_type")
        meal_index = self.meal_type_filter.findData(meal_type)

        if meal_index >= 0:
            self.meal_type_filter.setCurrentIndex(meal_index)

        quantity = self.existing_meal.get("quantity_grams")

        if isinstance(quantity, (int, float)):
            self.quantity_input.setValue(float(quantity))

    def _validate_and_accept(self):
        if self.food_filter.currentData() is None:
            NotificationDialog.warning(
                self,
                "Food Required",
                "Please select an available food.",
            )
            return

        if self.quantity_input.value() <= 0:
            NotificationDialog.warning(
                self,
                "Invalid Quantity",
                "Quantity must be greater than zero.",
            )
            return

        self.accept()

    def get_values(self):
        return {
            "food_id": self.food_filter.currentData(),
            "meal_type": self.meal_type_filter.currentData(),
            "quantity_grams": self.quantity_input.value(),
        }

    def _apply_styles(self):
        apply_theme(self)


class MealTrackingPage(QWidget):
    """Meal logging and daily nutrition tracking interface."""

    MEAL_TYPES = (
        "breakfast",
        "lunch",
        "dinner",
        "snack",
    )

    def __init__(
        self,
        database_manager,
        session_manager,
        parent=None,
    ):
        super().__init__(parent)

        if database_manager is None:
            raise ValueError("A DatabaseManager is required.")

        if session_manager is None:
            raise ValueError("A SessionManager is required.")

        self.database_manager = database_manager
        self.session_manager = session_manager

        self.food_service = FoodCatalogService(
            database_manager=self.database_manager
        )

        self.meal_service = MealLogService(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )

        self.summary_service = DailyNutritionSummaryService(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )

        self.current_user_id = (
            self.session_manager.get_current_user_id()
        )

        if self.current_user_id is None:
            raise ValueError(
                "An authenticated user is required for meal tracking."
            )

        self.foods = []

        self._build_ui()
        self._load_foods()
        self.refresh_data()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        title = QLabel("Meal Tracking")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        description = QLabel(
            "Record your meals and review your daily nutritional intake."
        )
        description.setObjectName("pageDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        # Date selection and actions.
        controls = QFrame()
        controls.setObjectName("panel")

        controls_layout = QHBoxLayout(controls)
        controls_layout.setContentsMargins(14, 12, 14, 12)
        controls_layout.setSpacing(10)

        date_label = QLabel("Tracking date:")
        date_label.setObjectName("mutedText")

        self.date_selector = QDateEdit()
        self.date_selector.setCalendarPopup(True)
        self.date_selector.setDisplayFormat("dd MMM yyyy")
        self.date_selector.setDate(QDate.currentDate())
        self.date_selector.dateChanged.connect(self.refresh_data)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("secondaryButton")
        self.refresh_button.clicked.connect(self.refresh_data)

        self.add_button = QPushButton("+ Add Meal")
        self.add_button.clicked.connect(self._add_meal)

        controls_layout.addWidget(date_label)
        controls_layout.addWidget(self.date_selector)
        controls_layout.addStretch()
        controls_layout.addWidget(self.refresh_button)
        controls_layout.addWidget(self.add_button)

        root.addWidget(controls)

        # Daily calorie overview.
        calorie_panel = QFrame()
        calorie_panel.setObjectName("caloriePanel")

        calorie_layout = QVBoxLayout(calorie_panel)
        calorie_layout.setContentsMargins(18, 16, 18, 16)
        calorie_layout.setSpacing(8)

        calorie_heading = QLabel("Daily Calorie Progress")
        calorie_heading.setObjectName("sectionHeading")
        calorie_layout.addWidget(calorie_heading)

        self.calorie_status = QLabel("Loading calorie information...")
        self.calorie_status.setObjectName("calorieStatus")
        self.calorie_status.setWordWrap(True)
        calorie_layout.addWidget(self.calorie_status)

        self.calorie_details = QLabel("")
        self.calorie_details.setObjectName("mutedText")
        self.calorie_details.setWordWrap(True)
        calorie_layout.addWidget(self.calorie_details)

        root.addWidget(calorie_panel)

        # Meal entries.
        meal_heading = QLabel("Logged Meals")
        meal_heading.setObjectName("sectionHeading")
        root.addWidget(meal_heading)

        self.meal_table = QTableWidget(0, 5)
        self.meal_table.setHorizontalHeaderLabels(
            [
                "Meal",
                "Food",
                "Quantity",
                "Category",
                "Actions",
            ]
        )

        self.meal_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.meal_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.meal_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.meal_table.setAlternatingRowColors(True)
        self.meal_table.verticalHeader().setVisible(False)

        header = self.meal_table.horizontalHeader()
        header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.Stretch,
        )
        header.setSectionResizeMode(
            2,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        header.setSectionResizeMode(
            3,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        header.setSectionResizeMode(
            4,
            QHeaderView.ResizeMode.ResizeToContents,
        )

        root.addWidget(self.meal_table, 2)

        self.meal_count_label = QLabel("No meals logged.")
        self.meal_count_label.setObjectName("mutedText")
        root.addWidget(self.meal_count_label)

        # Nutrient summary.
        nutrient_heading = QLabel("Daily Nutrient Summary")
        nutrient_heading.setObjectName("sectionHeading")
        root.addWidget(nutrient_heading)

        self.nutrient_table = QTableWidget(0, 4)
        self.nutrient_table.setHorizontalHeaderLabels(
            [
                "Nutrient",
                "Complete Total",
                "Known Partial Total",
                "Data Status",
            ]
        )

        self.nutrient_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.nutrient_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.nutrient_table.setAlternatingRowColors(True)
        self.nutrient_table.verticalHeader().setVisible(False)

        nutrient_header = self.nutrient_table.horizontalHeader()
        nutrient_header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch,
        )
        nutrient_header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        nutrient_header.setSectionResizeMode(
            2,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        nutrient_header.setSectionResizeMode(
            3,
            QHeaderView.ResizeMode.ResizeToContents,
        )

        root.addWidget(self.nutrient_table, 2)

        self.quality_warning = QLabel("")
        self.quality_warning.setObjectName("warningText")
        self.quality_warning.setWordWrap(True)
        self.quality_warning.hide()
        root.addWidget(self.quality_warning)

        self._apply_styles()

    def _load_foods(self):
        try:
            result = self.food_service.get_foods(
                limit=200,
                offset=0,
            )

            self.foods = result["foods"]

        except Exception as error:
            self.foods = []
            self._show_error(
                "Unable to load food catalogue",
                error,
            )

    def _get_selected_date(self):
        return self.date_selector.date().toString("yyyy-MM-dd")

    def refresh_data(self):
        if not hasattr(self, "meal_table"):
            return

        meal_date = self._get_selected_date()

        try:
            meals = self.meal_service.get_user_meal_logs(
                self.current_user_id,
                meal_date=meal_date,
            )

            summary = self.summary_service.get_daily_summary(
                self.current_user_id,
                meal_date,
            )

            self._populate_meals(meals)
            self._populate_nutrients(summary)
            self._populate_calorie_progress(summary)
            self._populate_quality_warning(summary)

        except Exception as error:
            self._show_error(
                "Unable to refresh meal tracking",
                error,
            )

    def _populate_meals(self, meals):
        self.meal_table.setRowCount(len(meals))

        for row, meal in enumerate(meals):
            meal_type = meal.get("meal_type") or "Unknown"

            self._set_table_item(
                self.meal_table,
                row,
                0,
                meal_type.title(),
            )

            self._set_table_item(
                self.meal_table,
                row,
                1,
                meal.get("food_name") or "Unknown Food",
            )

            quantity = meal.get("quantity_grams")

            quantity_text = (
                f"{quantity:g} g"
                if isinstance(quantity, (int, float))
                else "Unavailable"
            )

            self._set_table_item(
                self.meal_table,
                row,
                2,
                quantity_text,
            )

            self._set_table_item(
                self.meal_table,
                row,
                3,
                meal.get("food_category") or "Uncategorized",
            )

            self.meal_table.item(row, 0).setData(
                Qt.ItemDataRole.UserRole,
                meal,
            )

            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 2, 4, 2)
            action_layout.setSpacing(6)

            edit_button = QPushButton("Edit")
            edit_button.setObjectName("secondaryButton")
            edit_button.clicked.connect(
                lambda checked=False, item=meal: self._edit_meal(item)
            )

            delete_button = QPushButton("Delete")
            delete_button.setObjectName("dangerButton")
            delete_button.clicked.connect(
                lambda checked=False, item=meal: self._delete_meal(item)
            )

            action_layout.addWidget(edit_button)
            action_layout.addWidget(delete_button)

            self.meal_table.setCellWidget(
                row,
                4,
                action_widget,
            )

        count = len(meals)

        self.meal_count_label.setText(
            f"{count} food entr{'y' if count == 1 else 'ies'} logged "
            f"for {self._get_selected_date()}."
        )

    def _populate_calorie_progress(self, summary):
        progress = summary["daily_calorie_progress"]

        status = progress.get("status")
        target = progress.get("daily_target")
        consumed = progress.get("consumed")
        difference = progress.get("remaining_or_over")
        percentage = progress.get("percentage_consumed")

        self.calorie_status.setText(
            progress.get("message") or "Calorie information unavailable."
        )

        if (
            status == "calculated"
            and target is not None
            and consumed is not None
        ):
            self.calorie_details.setText(
                f"Consumed: {consumed:,.2f} kcal    |    "
                f"Target: {target:,.2f} kcal    |    "
                f"{'Remaining' if difference >= 0 else 'Over target'}: "
                f"{abs(difference):,.2f} kcal    |    "
                f"Progress: {percentage:,.2f}%"
            )

        elif target is not None:
            self.calorie_details.setText(
                f"Estimated daily target: {target:,.2f} kcal"
            )

        else:
            self.calorie_details.setText(
                "A daily calorie target is currently unavailable."
            )

    def _populate_nutrients(self, summary):
        nutrients = summary.get("daily_totals", {})

        self.nutrient_table.setRowCount(len(nutrients))

        for row, (name, data) in enumerate(nutrients.items()):
            unit = data.get("unit") or ""

            total = data.get("total")
            partial = data.get("partial_total")
            complete = data.get("complete", False)

            total_text = (
                f"{total:,.4f} {unit}".strip()
                if total is not None
                else "Unavailable"
            )

            partial_text = (
                f"{partial:,.4f} {unit}".strip()
                if partial is not None
                else "Unavailable"
            )

            if complete:
                status_text = "Complete"
            else:
                missing = data.get("missing_food_count", 0)
                status_text = f"Incomplete ({missing} missing)"

            self._set_table_item(
                self.nutrient_table,
                row,
                0,
                name,
            )

            self._set_table_item(
                self.nutrient_table,
                row,
                1,
                total_text,
            )

            self._set_table_item(
                self.nutrient_table,
                row,
                2,
                partial_text,
            )

            self._set_table_item(
                self.nutrient_table,
                row,
                3,
                status_text,
            )

    def _populate_quality_warning(self, summary):
        quality = summary.get("meal_tracking_quality", {})
        data_quality = summary.get("data_quality", {})

        warnings = []

        if not data_quality.get("has_logged_foods"):
            warnings.append(
                "No meals have been recorded for this date."
            )

        if not quality.get("quantities_valid", True):
            warnings.append(
                "One or more meal quantities are invalid."
            )

        if not quality.get("meal_types_valid", True):
            warnings.append(
                "One or more meal categories are invalid."
            )

        if not quality.get("food_records_valid", True):
            warnings.append(
                "One or more logged food records could not be matched."
            )

        if quality.get("duplicate_entries_detected"):
            warnings.append(
                "Potential duplicate meal entries were detected. "
                "Review your log if necessary."
            )

        incomplete_count = sum(
            1
            for nutrient in summary.get("daily_totals", {}).values()
            if not nutrient.get("complete", False)
        )

        if data_quality.get("has_logged_foods") and incomplete_count:
            warnings.append(
                f"{incomplete_count} nutrient measurements are "
                "incomplete because some food records lack nutrient data."
            )

        food_group_quality = summary.get("food_group_quality", {})

        if (
            data_quality.get("has_logged_foods")
            and not food_group_quality.get(
                "measurements_available",
                False,
            )
        ):
            warnings.append(
                "Some food-group measurements are unavailable because "
                "food classification coverage is incomplete."
            )

        if warnings:
            self.quality_warning.setText(
                "Data quality information:\n"
                + "\n".join(f"• {warning}" for warning in warnings)
            )
            self.quality_warning.show()
        else:
            self.quality_warning.clear()
            self.quality_warning.hide()

    def _add_meal(self):
        if not self.foods:
            NotificationDialog.information(
                self,
                "No Foods Available",
                "There are no active foods available in the catalogue.",
            )
            return

        dialog = MealEntryDialog(
            foods=self.foods,
            meal_types=self.MEAL_TYPES,
            parent=self,
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        values = dialog.get_values()

        try:
            self.meal_service.create_meal_log(
                user_id=self.current_user_id,
                food_id=values["food_id"],
                quantity_grams=values["quantity_grams"],
                meal_type=values["meal_type"],
                meal_date=self._get_selected_date(),
            )

            self.refresh_data()

        except Exception as error:
            self._show_error(
                "Unable to add meal",
                error,
            )

    def _edit_meal(self, meal):
        dialog = MealEntryDialog(
            foods=self.foods,
            meal_types=self.MEAL_TYPES,
            existing_meal=meal,
            parent=self,
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        values = dialog.get_values()

        try:
            updated = self.meal_service.update_meal_log(
                user_id=self.current_user_id,
                meal_id=meal["meal_id"],
                food_id=values["food_id"],
                quantity_grams=values["quantity_grams"],
                meal_type=values["meal_type"],
            )

            if not updated:
                NotificationDialog.information(
                    self,
                    "Meal Not Found",
                    "This meal entry is no longer available.",
                )

            self.refresh_data()

        except Exception as error:
            self._show_error(
                "Unable to update meal",
                error,
            )

    def _delete_meal(self, meal):
        food_name = meal.get("food_name") or "this food"

        confirmed = NotificationDialog.confirm(
            self,
            "Delete Meal Entry",
            f"Are you sure you want to delete '{food_name}'?",
        )

        if not confirmed:
            return

        try:
            deleted = self.meal_service.delete_meal_log(
                user_id=self.current_user_id,
                meal_id=meal["meal_id"],
            )

            if not deleted:
                NotificationDialog.information(
                    self,
                    "Meal Not Found",
                    "This meal entry is no longer available.",
                )

            self.refresh_data()

        except Exception as error:
            self._show_error(
                "Unable to delete meal",
                error,
            )

    @staticmethod
    def _set_table_item(table, row, column, value):
        item = QTableWidgetItem(str(value))
        item.setFlags(
            item.flags()
            & ~Qt.ItemFlag.ItemIsEditable
        )
        table.setItem(row, column, item)

    def _show_error(self, title, error):
        NotificationDialog.error(
            self,
            title,
            str(error),
        )

    def _apply_styles(self):
        apply_theme(self)


# Keep the established import path while routing the app to the monitoring
# screen. Meal entry now belongs to DailyMealLogPage.
from src.nutrition_expert.ui.phase2_pages import MealTrackingPage as MealTrackingPage
