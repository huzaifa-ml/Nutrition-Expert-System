from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.nutrition_expert.services.food_catalog_service import (
    FoodCatalogService,
)
from src.nutrition_expert.ui.notifications import NotificationDialog


from src.nutrition_expert.ui.theme import apply_theme

class FoodDetailsDialog(QDialog):
    """Display detailed nutritional and safety information for one food."""

    def __init__(self, food, parent=None):
        super().__init__(parent)

        self.food = food

        self.setWindowTitle(f"Food Details - {food.get('name', 'Food')}")
        self.setMinimumSize(850, 650)

        self._build_ui()
        self._apply_styles()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(16)

        title = QLabel(self.food.get("name", "Unknown Food"))
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        category = self.food.get("category") or "Uncategorized"
        preparation = self.food.get("preparation") or "Not specified"
        dietary_type = self.food.get("dietary_type") or "Unknown"

        overview = QLabel(
            f"Category: {category}    |    "
            f"Preparation: {preparation}    |    "
            f"Dietary type: {dietary_type.replace('_', ' ').title()}"
        )
        overview.setWordWrap(True)
        overview.setObjectName("mutedText")
        layout.addWidget(overview)

        photo_placeholder = QFrame()
        photo_placeholder.setObjectName("foodPhotoPlaceholder")
        photo_placeholder.setMinimumHeight(78)
        placeholder_layout = QVBoxLayout(photo_placeholder)
        placeholder_layout.setContentsMargins(12, 10, 12, 10)
        placeholder_label = QLabel(
            "No verified photo is available for this food record yet."
        )
        placeholder_label.setObjectName("mutedText")
        placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder_label.setWordWrap(True)
        placeholder_layout.addWidget(placeholder_label)
        layout.addWidget(photo_placeholder)

        halal = self.food.get("halal_assessment", {})
        halal_status = halal.get("status", "unknown")

        halal_label = QLabel(
            f"Halal assessment: {self._format_status(halal_status)}"
        )
        halal_label.setObjectName("sectionHeading")
        layout.addWidget(halal_label)

        halal_details = self._format_source_details(halal)
        halal_info = QLabel(halal_details)
        halal_info.setWordWrap(True)
        halal_info.setObjectName("mutedText")
        layout.addWidget(halal_info)

        layout.addWidget(self._create_section_label("Nutritional Information"))

        nutrients = self.food.get("nutrients", [])

        self.nutrient_table = QTableWidget(len(nutrients), 4)
        self.nutrient_table.setHorizontalHeaderLabels(
            ["Nutrient", "Amount", "Basis", "Source"]
        )
        self.nutrient_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.nutrient_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.nutrient_table.setAlternatingRowColors(True)
        self.nutrient_table.verticalHeader().setVisible(False)

        header = self.nutrient_table.horizontalHeader()
        header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch,
        )
        header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        header.setSectionResizeMode(
            2,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        header.setSectionResizeMode(
            3,
            QHeaderView.ResizeMode.Stretch,
        )

        for row, nutrient in enumerate(nutrients):
            name = nutrient.get("name") or "Unknown"
            amount = nutrient.get("amount")
            unit = nutrient.get("unit") or ""
            basis = nutrient.get("basis_grams")
            source = nutrient.get("source_title") or (
                nutrient.get("source_organization") or "Not available"
            )

            amount_text = (
                f"{amount:g} {unit}".strip()
                if isinstance(amount, (int, float))
                else "Unavailable"
            )

            basis_text = (
                f"per {basis:g} g"
                if isinstance(basis, (int, float))
                else "Not specified"
            )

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
                amount_text,
            )
            self._set_table_item(
                self.nutrient_table,
                row,
                2,
                basis_text,
            )
            self._set_table_item(
                self.nutrient_table,
                row,
                3,
                source,
            )

        if not nutrients:
            self.nutrient_table.setRowCount(1)
            self._set_table_item(
                self.nutrient_table,
                0,
                0,
                "No nutrient records available.",
            )

        self.nutrient_table.setMinimumHeight(190)
        layout.addWidget(self.nutrient_table)

        layout.addWidget(self._create_section_label("Allergen Assessments"))

        allergen_assessments = self.food.get(
            "allergen_assessments",
            [],
        )

        self.allergen_table = QTableWidget(
            len(allergen_assessments),
            3,
        )
        self.allergen_table.setHorizontalHeaderLabels(
            ["Allergen", "Category", "Assessment"]
        )
        self.allergen_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.allergen_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.allergen_table.setAlternatingRowColors(True)
        self.allergen_table.verticalHeader().setVisible(False)

        allergen_header = self.allergen_table.horizontalHeader()
        allergen_header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch,
        )
        allergen_header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.Stretch,
        )
        allergen_header.setSectionResizeMode(
            2,
            QHeaderView.ResizeMode.ResizeToContents,
        )

        for row, assessment in enumerate(allergen_assessments):
            self._set_table_item(
                self.allergen_table,
                row,
                0,
                assessment.get("allergen_name") or "Unknown",
            )
            self._set_table_item(
                self.allergen_table,
                row,
                1,
                assessment.get("category") or "Unspecified",
            )
            self._set_table_item(
                self.allergen_table,
                row,
                2,
                self._format_status(
                    assessment.get("status", "unknown")
                ),
            )

        if not allergen_assessments:
            self.allergen_table.setRowCount(1)
            self._set_table_item(
                self.allergen_table,
                0,
                0,
                "No allergen records available.",
            )

        self.allergen_table.setMinimumHeight(150)
        layout.addWidget(self.allergen_table)

        warning = QLabel(
            "Unknown means that sufficient assessment evidence is "
            "not available. It does not mean the food is safe or "
            "free from an allergen."
        )
        warning.setWordWrap(True)
        warning.setObjectName("warningText")
        layout.addWidget(warning)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close
        )
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    @staticmethod
    def _create_section_label(text):
        label = QLabel(text)
        label.setObjectName("sectionHeading")
        return label

    @staticmethod
    def _set_table_item(table, row, column, text):
        item = QTableWidgetItem(str(text))
        item.setFlags(
            item.flags()
            & ~Qt.ItemFlag.ItemIsEditable
        )
        table.setItem(row, column, item)

    @staticmethod
    def _format_status(status):
        labels = {
            "verified_halal": "Verified Halal",
            "not_halal": "Not Halal",
            "contains": "Contains",
            "free_from": "Verified Free From",
            "unknown": "Unknown",
        }

        return labels.get(
            status,
            str(status).replace("_", " ").title(),
        )

    @staticmethod
    def _format_source_details(assessment):
        parts = []

        organization = assessment.get("source_organization")
        title = assessment.get("source_title")
        reviewed_at = assessment.get("reviewed_at")
        notes = assessment.get("notes")

        if organization:
            parts.append(f"Organization: {organization}")

        if title:
            parts.append(f"Source: {title}")

        if reviewed_at:
            parts.append(f"Reviewed: {reviewed_at}")

        if notes:
            parts.append(f"Notes: {notes}")

        return "\n".join(parts) if parts else (
            "No supporting assessment information available."
        )

    def _apply_styles(self):
        apply_theme(self)


class FoodDatabasePage(QWidget):
    """Searchable read-only food database interface."""

    PAGE_SIZE = 25

    def __init__(self, database_manager=None, parent=None):
        super().__init__(parent)

        self.food_service = FoodCatalogService(database_manager)
        self.current_offset = 0
        self.total_count = 0

        self._build_ui()
        self._load_filter_options()
        self.load_foods()

    def _build_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(28, 24, 28, 24)
        root_layout.setSpacing(18)

        title = QLabel("Food Database")
        title.setObjectName("pageTitle")
        root_layout.addWidget(title)

        description = QLabel(
            "Explore available foods, nutritional information, "
            "and evidence-backed food assessments."
        )
        description.setObjectName("pageDescription")
        description.setWordWrap(True)
        root_layout.addWidget(description)

        filters = QFrame()
        filters.setObjectName("filterPanel")

        filter_layout = QHBoxLayout(filters)
        filter_layout.setContentsMargins(14, 12, 14, 12)
        filter_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search foods...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.returnPressed.connect(self._apply_filters)

        self.category_filter = QComboBox()
        self.category_filter.addItem("All categories", None)
        self.category_filter.currentIndexChanged.connect(
            self._apply_filters
        )

        self.dietary_filter = QComboBox()
        self.dietary_filter.addItem("All dietary types", None)
        self.dietary_filter.currentIndexChanged.connect(
            self._apply_filters
        )

        self.halal_filter = QComboBox()
        self.halal_filter.addItem("All halal assessments", None)
        self.halal_filter.addItem("Verified halal", "verified_halal")
        self.halal_filter.addItem("Not halal", "not_halal")
        self.halal_filter.addItem("Unknown", "unknown")
        self.halal_filter.currentIndexChanged.connect(self._apply_filters)

        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self._apply_filters)

        self.reset_button = QPushButton("Reset")
        self.reset_button.setObjectName("secondaryButton")
        self.reset_button.clicked.connect(self._reset_filters)

        filter_layout.addWidget(self.search_input, 3)
        filter_layout.addWidget(self.category_filter, 2)
        filter_layout.addWidget(self.dietary_filter, 2)
        filter_layout.addWidget(self.halal_filter, 2)
        filter_layout.addWidget(self.search_button)
        filter_layout.addWidget(self.reset_button)

        root_layout.addWidget(filters)

        self.result_label = QLabel("Loading foods...")
        self.result_label.setObjectName("mutedText")
        root_layout.addWidget(self.result_label)

        self.food_table = QTableWidget(0, 5)
        self.food_table.setObjectName("foodDatabaseTable")
        self.food_table.setHorizontalHeaderLabels(
            [
                "Food",
                "Category",
                "Preparation",
                "Dietary Type",
                "Halal Assessment",
            ]
        )

        self.food_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.food_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.food_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.food_table.setAlternatingRowColors(True)
        self.food_table.setShowGrid(False)
        self.food_table.verticalHeader().setDefaultSectionSize(42)
        self.food_table.setWordWrap(True)
        self.food_table.verticalHeader().setVisible(False)
        self.food_table.horizontalHeader().setStretchLastSection(True)
        self.food_table.horizontalHeader().setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch,
        )
        self.food_table.horizontalHeader().setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        self.food_table.horizontalHeader().setSectionResizeMode(
            2,
            QHeaderView.ResizeMode.Stretch,
        )
        self.food_table.horizontalHeader().setSectionResizeMode(
            3,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        self.food_table.horizontalHeader().setSectionResizeMode(
            4,
            QHeaderView.ResizeMode.ResizeToContents,
        )

        self.food_table.doubleClicked.connect(
            self._open_selected_food
        )

        root_layout.addWidget(self.food_table, 1)

        bottom_layout = QHBoxLayout()

        self.previous_button = QPushButton("Previous")
        self.previous_button.setObjectName("secondaryButton")
        self.previous_button.clicked.connect(self._previous_page)

        self.page_label = QLabel("Page 1")
        self.page_label.setObjectName("mutedText")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.next_button = QPushButton("Next")
        self.next_button.setObjectName("secondaryButton")
        self.next_button.clicked.connect(self._next_page)

        self.details_button = QPushButton("View Details")
        self.details_button.clicked.connect(
            self._open_selected_food
        )

        bottom_layout.addWidget(self.previous_button)
        bottom_layout.addWidget(self.page_label, 1)
        bottom_layout.addWidget(self.next_button)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.details_button)

        root_layout.addLayout(bottom_layout)

        self._apply_styles()

    def _load_filter_options(self):
        try:
            categories = self.food_service.get_categories()
            dietary_types = self.food_service.get_dietary_types()

            self.category_filter.blockSignals(True)
            for category in categories:
                self.category_filter.addItem(
                    category,
                    category,
                )
            self.category_filter.blockSignals(False)

            self.dietary_filter.blockSignals(True)
            for dietary_type in dietary_types:
                display = dietary_type.replace("_", " ").title()
                self.dietary_filter.addItem(
                    display,
                    dietary_type,
                )
            self.dietary_filter.blockSignals(False)

        except Exception as error:
            self._show_error(
                "Unable to load food filters",
                error,
            )

    def load_foods(self):
        search = self.search_input.text().strip() or None
        category = self.category_filter.currentData()
        dietary_type = self.dietary_filter.currentData()
        halal_status = self.halal_filter.currentData()

        try:
            result = self.food_service.get_foods(
                search=search,
                category=category,
                dietary_type=dietary_type,
                halal_status=halal_status,
                limit=self.PAGE_SIZE,
                offset=self.current_offset,
            )

            foods = result["foods"]
            self.total_count = result["total_count"]

            self.food_table.setRowCount(len(foods))

            for row, food in enumerate(foods):
                self._set_food_item(
                    row,
                    0,
                    food.get("name") or "Unknown",
                )
                self._set_food_item(
                    row,
                    1,
                    food.get("category") or "Uncategorized",
                )
                self._set_food_item(
                    row,
                    2,
                    food.get("preparation") or "Not specified",
                )
                self._set_food_item(
                    row,
                    3,
                    (food.get("dietary_type") or "unknown")
                    .replace("_", " ")
                    .title(),
                )
                self._set_food_item(
                    row,
                    4,
                    self._format_halal_status(
                        food.get("halal_status", "unknown")
                    ),
                )

                self.food_table.item(row, 0).setData(
                    Qt.ItemDataRole.UserRole,
                    food.get("food_id"),
                )

            start = self.current_offset + 1 if foods else 0
            end = self.current_offset + len(foods)

            self.result_label.setText(
                f"Showing {start}-{end} of {self.total_count} foods"
            )

            page_number = (
                self.current_offset // self.PAGE_SIZE
            ) + 1
            total_pages = max(
                1,
                (self.total_count + self.PAGE_SIZE - 1)
                // self.PAGE_SIZE,
            )

            self.page_label.setText(
                f"Page {page_number} of {total_pages}"
            )

            self.previous_button.setEnabled(
                self.current_offset > 0
            )
            self.next_button.setEnabled(
                result["has_more"]
            )

        except Exception as error:
            self._show_error(
                "Unable to load food database",
                error,
            )

    def _set_food_item(self, row, column, value):
        item = QTableWidgetItem(str(value))
        item.setFlags(
            item.flags()
            & ~Qt.ItemFlag.ItemIsEditable
        )
        self.food_table.setItem(row, column, item)

    @staticmethod
    def _format_halal_status(status):
        labels = {
            "verified_halal": "Verified Halal",
            "not_halal": "Not Halal",
            "unknown": "Unknown",
        }

        return labels.get(
            status,
            str(status).replace("_", " ").title(),
        )

    def _apply_filters(self):
        self.current_offset = 0
        self.load_foods()

    def _reset_filters(self):
        self.search_input.clear()

        self.category_filter.setCurrentIndex(0)
        self.dietary_filter.setCurrentIndex(0)
        self.halal_filter.setCurrentIndex(0)

        self.current_offset = 0
        self.load_foods()

    def _previous_page(self):
        if self.current_offset <= 0:
            return

        self.current_offset = max(
            0,
            self.current_offset - self.PAGE_SIZE,
        )
        self.load_foods()

    def _next_page(self):
        if self.current_offset + self.PAGE_SIZE >= self.total_count:
            return

        self.current_offset += self.PAGE_SIZE
        self.load_foods()

    def _open_selected_food(self):
        selected_row = self.food_table.currentRow()

        if selected_row < 0:
            NotificationDialog.information(
                self,
                "Select a Food",
                "Please select a food record first.",
            )
            return

        item = self.food_table.item(selected_row, 0)

        if item is None:
            return

        food_id = item.data(Qt.ItemDataRole.UserRole)

        if food_id is None:
            return

        try:
            food = self.food_service.get_food_details(food_id)

            if food is None:
                NotificationDialog.information(
                    self,
                    "Food Unavailable",
                    "This food is no longer available in the catalogue.",
                )
                self.load_foods()
                return

            dialog = FoodDetailsDialog(food, self)
            dialog.exec()

        except Exception as error:
            self._show_error(
                "Unable to load food details",
                error,
            )

    def _show_error(self, title, error):
        NotificationDialog.error(
            self,
            title,
            str(error),
        )

    def _apply_styles(self):
        apply_theme(self)
