
from datetime import date

from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QDateEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from matplotlib.figure import Figure

from src.nutrition_expert.services.nutrition_report_service import (
    NutritionReportService,
)
from src.nutrition_expert.ui.theme import COLORS
from src.nutrition_expert.ui.chart_canvas import ScrollableFigureCanvas


from src.nutrition_expert.ui.theme import apply_theme

class ReportsPage(QWidget):
    """Authenticated user's date-range nutrition reports and analytics."""

    BACKGROUND = COLORS["background"]
    PANEL = COLORS["surface"]
    ACCENT = COLORS["accent"]
    TEXT = COLORS["text"]
    MUTED = COLORS["secondary_text"]
    GRID = COLORS["border"]
    SECONDARY = COLORS["information"]

    def __init__(
        self,
        database_manager,
        session_manager,
        parent=None,
    ):
        super().__init__(parent)

        if database_manager is None:
            raise ValueError("DatabaseManager is required.")

        if session_manager is None:
            raise ValueError("SessionManager is required.")

        if not session_manager.is_authenticated():
            raise PermissionError(
                "An authenticated session is required."
            )

        self.database_manager = database_manager
        self.session_manager = session_manager
        self.current_user_id = (
            session_manager.get_current_user_id()
        )

        if self.current_user_id is None:
            raise PermissionError(
                "No authenticated user is available."
            )

        self.report_service = NutritionReportService(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )

        self.last_error = None
        self.current_report = None

        self._build_ui()
        self.refresh_data()

    # --------------------------------------------------
    # UI construction
    # --------------------------------------------------

    def _build_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # One scroll area for the entire Reports page.
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("reportsScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.scroll_area.setStyleSheet("")

        self.page_content = QWidget()
        # Public alias retained for page consumers and UI tests that inspect
        # the report's child widgets without depending on the scroll wrapper.
        self.content_widget = self.page_content
        self.page_content.setObjectName("reportsPageContent")

        page_layout = QVBoxLayout(self.page_content)
        page_layout.setContentsMargins(28, 24, 28, 24)
        page_layout.setSpacing(16)

        # Header
        header_layout = QVBoxLayout()
        header_layout.setSpacing(5)

        title = QLabel("Reports & Analytics")
        title.setObjectName("pageTitle")

        description = QLabel(
            "Review nutrition trends, meal distribution, "
            "food groups, and tracking data quality."
        )
        description.setObjectName("pageDescription")
        description.setWordWrap(True)

        header_layout.addWidget(title)
        header_layout.addWidget(description)

        page_layout.addLayout(header_layout)

        # Date controls
        controls = QFrame()
        controls.setObjectName("reportsControls")

        controls_layout = QHBoxLayout(controls)
        controls_layout.setContentsMargins(18, 14, 18, 14)
        controls_layout.setSpacing(12)

        start_label = QLabel("From")

        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDisplayFormat("dd MMM yyyy")
        self.start_date_edit.setDate(
            QDate.currentDate().addDays(-6)
        )
        self.start_date_edit.setMaximumDate(
            QDate.currentDate()
        )

        end_label = QLabel("To")

        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDisplayFormat("dd MMM yyyy")
        self.end_date_edit.setDate(QDate.currentDate())
        self.end_date_edit.setMaximumDate(
            QDate.currentDate()
        )

        self.generate_button = QPushButton("Generate Report")
        self.generate_button.setObjectName("primaryButton")
        self.generate_button.clicked.connect(
            self.refresh_data
        )

        self.reset_button = QPushButton("Last 7 Days")
        self.reset_button.setObjectName("secondaryButton")
        self.reset_button.clicked.connect(
            self._set_last_seven_days
        )

        controls_layout.addWidget(start_label)
        controls_layout.addWidget(self.start_date_edit)
        controls_layout.addWidget(end_label)
        controls_layout.addWidget(self.end_date_edit)
        controls_layout.addWidget(self.generate_button)
        controls_layout.addWidget(self.reset_button)
        controls_layout.addStretch()

        page_layout.addWidget(controls)

        # Status
        self.status_label = QLabel(
            "Select a date range to generate a report."
        )
        self.status_label.setObjectName("statusLabel")
        self.status_label.setWordWrap(True)

        page_layout.addWidget(self.status_label)

        # Report charts and tables
        self.report_container = QWidget()
        self.report_container.setObjectName(
            "reportsContentContainer"
        )

        self.content_layout = QVBoxLayout(
            self.report_container
        )
        self.content_layout.setContentsMargins(0, 4, 0, 4)
        self.content_layout.setSpacing(16)

        page_layout.addWidget(self.report_container)

        self.scroll_area.setWidget(self.page_content)
        root_layout.addWidget(self.scroll_area)

        # Reports-specific styling uses the application's teal palette.
        apply_theme(self)

    # --------------------------------------------------
    # Date handling
    # --------------------------------------------------

    def _set_last_seven_days(self):
        today = QDate.currentDate()

        self.start_date_edit.setDate(
            today.addDays(-6)
        )
        self.end_date_edit.setDate(today)

        self.refresh_data()

    def _get_selected_dates(self):
        start_date = self.start_date_edit.date().toString(
            "yyyy-MM-dd"
        )
        end_date = self.end_date_edit.date().toString(
            "yyyy-MM-dd"
        )

        return start_date, end_date

    # --------------------------------------------------
    # Report loading
    # --------------------------------------------------

    def refresh_data(self):
        if not self.session_manager.is_authenticated():
            self.last_error = (
                "Your session has expired. Please log in again."
            )
            self.current_report = None
            self._clear_content()
            self.status_label.setText(self.last_error)
            return

        current_user_id = (
            self.session_manager.get_current_user_id()
        )

        if current_user_id != self.current_user_id:
            self.last_error = (
                "The active account has changed. "
                "Reopen this page for the new account."
            )
            self.current_report = None
            self._clear_content()
            self.status_label.setText(self.last_error)
            return

        start_date, end_date = self._get_selected_dates()

        if start_date > end_date:
            self.last_error = (
                "The start date cannot be later than the end date."
            )
            self.current_report = None
            self._clear_content()
            self.status_label.setText(self.last_error)
            return

        if (
            date.fromisoformat(end_date)
            - date.fromisoformat(start_date)
        ).days + 1 > NutritionReportService.MAX_REPORT_DAYS:
            self.last_error = (
                "The selected range cannot exceed 366 days."
            )
            self.current_report = None
            self._clear_content()
            self.status_label.setText(self.last_error)
            return

        self.generate_button.setEnabled(False)
        self.status_label.setText("Generating report...")

        try:
            report = self.report_service.get_date_range_report(
                user_id=self.current_user_id,
                start_date=start_date,
                end_date=end_date,
            )

            self.current_report = report
            self.last_error = None

            self._render_report(report)

            self.status_label.setText(
                f"Report generated for {report['user_name']} "
                f"({report['start_date']} to {report['end_date']})."
            )

        except Exception as error:
            self.current_report = None
            self.last_error = str(error)
            self._clear_content()
            self.status_label.setText(
                f"Unable to generate report: {self.last_error}"
            )

        finally:
            self.generate_button.setEnabled(True)

    # --------------------------------------------------
    # Content rendering
    # --------------------------------------------------

    def _clear_content(self):
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

            elif item.layout() is not None:
                self._clear_nested_layout(item.layout())

    def _clear_nested_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)

            if item.widget() is not None:
                item.widget().deleteLater()

            elif item.layout() is not None:
                self._clear_nested_layout(item.layout())

    def _render_report(self, report):
        self._clear_content()

        self._add_summary_cards(report)
        self._add_calorie_trends(report)
        self._add_nutrient_trends(report)
        self._add_meal_distribution(report)
        self._add_food_group_trends(report)
        self._add_data_quality(report)

        self.content_layout.addStretch()

    # --------------------------------------------------
    # Reusable UI components
    # --------------------------------------------------

    def _create_panel(self, title):
        panel = QFrame()
        panel.setObjectName("panel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(12)

        heading = QLabel(title)
        heading.setObjectName("sectionTitle")

        layout.addWidget(heading)

        return panel, layout

    def _create_metric_card(self, label, value):
        card = QFrame()
        card.setObjectName("panel")
        card.setMinimumHeight(94)
        card.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        layout = QVBoxLayout(card)
        layout.setContentsMargins(15, 13, 15, 13)
        layout.setSpacing(6)

        value_label = QLabel(str(value))
        value_label.setObjectName("metricValue")
        value_label.setWordWrap(True)

        label_widget = QLabel(label)
        label_widget.setObjectName("metricLabel")
        label_widget.setWordWrap(True)

        layout.addWidget(value_label)
        layout.addWidget(label_widget)

        return card

    def _create_table(self, headers, rows):
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setRowCount(len(rows))

        table.setAlternatingRowColors(True)
        table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        table.verticalHeader().setVisible(False)

        header = table.horizontalHeader()
        header.setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                item = QTableWidgetItem(
                    self._display_value(value)
                )
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter
                    | Qt.AlignmentFlag.AlignLeft
                )
                table.setItem(
                    row_index,
                    column_index,
                    item,
                )

        table.resizeRowsToContents()
        table.setMinimumHeight(
            min(420, max(90, (len(rows) + 1) * 42))
        )

        return table

    def _create_chart(self, draw_function, height=300):
        figure = Figure(
            figsize=(8, height / 100),
            dpi=100,
            facecolor=self.PANEL,
        )

        axes = figure.add_subplot(111)
        axes.set_facecolor(self.PANEL)

        canvas = ScrollableFigureCanvas(figure)
        canvas.setMinimumHeight(height)
        canvas.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        self._style_axes(axes)

        draw_function(axes)

        figure.tight_layout(pad=2.0)
        canvas.draw()

        return canvas

    def _style_axes(self, axes):
        axes.tick_params(
            axis="both",
            colors=self.MUTED,
            labelsize=9,
        )

        axes.xaxis.label.set_color(self.MUTED)
        axes.yaxis.label.set_color(self.MUTED)
        axes.title.set_color(self.TEXT)

        axes.grid(
            True,
            axis="y",
            color=self.GRID,
            linewidth=0.7,
            alpha=0.8,
        )

        axes.set_axisbelow(True)

        for spine in axes.spines.values():
            spine.set_color(self.GRID)

    @staticmethod
    def _display_value(value, unit=None):
        if value is None:
            return "Unavailable"

        if isinstance(value, bool):
            return "Yes" if value else "No"

        if isinstance(value, int):
            formatted = f"{value:,}"

        elif isinstance(value, float):
            formatted = f"{value:,.2f}".rstrip("0").rstrip(".")

        else:
            formatted = str(value)

        if unit:
            return f"{formatted} {unit}"

        return formatted

    @staticmethod
    def _format_date(value):
        try:
            return date.fromisoformat(value).strftime(
                "%d %b %Y"
            )
        except (TypeError, ValueError):
            return str(value)

    @staticmethod
    def _short_date_labels(values):
        if len(values) <= 14:
            return [
                ReportsPage._format_date(value)
                for value in values
            ]

        step = max(1, len(values) // 10)

        return [
            (
                ReportsPage._format_date(value)
                if index % step == 0
                else ""
            )
            for index, value in enumerate(values)
        ]

    def _show_chart_message(self, axes, message):
        axes.clear()
        axes.set_facecolor(self.PANEL)
        axes.text(
            0.5,
            0.5,
            message,
            transform=axes.transAxes,
            ha="center",
            va="center",
            color=self.MUTED,
            fontsize=11,
        )
        axes.set_xticks([])
        axes.set_yticks([])

        for spine in axes.spines.values():
            spine.set_visible(False)

    # --------------------------------------------------
    # Summary
    # --------------------------------------------------

    def _add_summary_cards(self, report):
        panel = QFrame()
        panel.setObjectName("panel")

        layout = QGridLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(12)

        metrics = [
            ("Days in report", report["day_count"]),
            ("Days with meals", report["days_with_meals"]),
            ("Days without meals", report["days_without_meals"]),
            ("Foods logged", report["total_logged_food_count"]),
        ]

        for index, (label, value) in enumerate(metrics):
            card = self._create_metric_card(label, value)
            layout.addWidget(
                card,
                index // 2,
                index % 2,
            )

        self.content_layout.addWidget(panel)

    # --------------------------------------------------
    # Calorie trends
    # --------------------------------------------------

    def _draw_calorie_chart(self, axes, report):
        trends = report["calorie_trends"]

        if not trends:
            self._show_chart_message(
                axes,
                "No calorie trend data available.",
            )
            return

        dates = [item["date"] for item in trends]
        targets = [item["daily_target"] for item in trends]

        consumed = []

        missing_statuses = {
            "no_data",
            "no_meals",
            "no_logged_foods",
            "no_entries",
            "unavailable",
        }

        for item in trends:
            status = str(item["status"]).lower()

            if status in missing_statuses:
                consumed.append(None)
            else:
                consumed.append(item["consumed"])

        positions = list(range(len(dates)))

        axes.plot(
            positions,
            targets,
            color=self.SECONDARY,
            marker="o",
            markersize=4,
            linewidth=2,
            label="Daily target",
        )

        axes.plot(
            positions,
            consumed,
            color=self.ACCENT,
            marker="o",
            markersize=4,
            linewidth=2,
            label="Consumed",
        )

        axes.set_title("Daily Calorie Intake", color=self.TEXT)
        axes.set_ylabel("Energy (kcal)")
        axes.set_xticks(positions)
        axes.set_xticklabels(
            self._short_date_labels(dates),
            rotation=35,
            ha="right",
        )

        axes.legend(
            facecolor=self.PANEL,
            edgecolor=self.GRID,
            labelcolor=self.TEXT,
            fontsize=9,
        )

    def _add_calorie_trends(self, report):
        panel, layout = self._create_panel(
            "Daily Calorie Trends"
        )

        if report["calorie_trends"]:
            layout.addWidget(
                self._create_chart(
                    lambda axes: self._draw_calorie_chart(
                        axes,
                        report,
                    ),
                    320,
                )
            )
        else:
            empty_label = QLabel(
                "No daily calorie records are available for this date range."
            )
            empty_label.setObjectName("emptyStateLabel")
            layout.addWidget(empty_label)

        rows = []

        for item in report["calorie_trends"]:
            rows.append([
                self._format_date(item["date"]),
                item["status"].replace("_", " ").title(),
                self._display_value(item["daily_target"], "kcal"),
                self._display_value(item["consumed"], "kcal"),
                self._display_value(
                    item["remaining_or_over"],
                    "kcal",
                ),
                self._display_value(
                    item["percentage_consumed"],
                    "%",
                ),
            ])

        if not rows:
            rows.append(["No data"] * 6)

        table = self._create_table(
            [
                "Date",
                "Status",
                "Target",
                "Consumed",
                "Remaining / Over",
                "Consumed %",
            ],
            rows,
        )

        layout.addWidget(table)
        self.content_layout.addWidget(panel)

    # --------------------------------------------------
    # Nutrient trends
    # --------------------------------------------------

    def _draw_nutrient_chart(self, axes, nutrient_name, data):
        daily_values = data["daily_values"]

        dates = [
            item["date"]
            for item in daily_values
        ]

        verified_values = [
            (
                item["total"]
                if item["complete"]
                and item["has_logged_foods"]
                else None
            )
            for item in daily_values
        ]

        if not any(value is not None for value in verified_values):
            self._show_chart_message(
                axes,
                "No complete measurements available.",
            )
            return

        positions = list(range(len(dates)))

        axes.plot(
            positions,
            verified_values,
            color=self.ACCENT,
            marker="o",
            markersize=4,
            linewidth=2,
        )

        axes.set_title(
            nutrient_name,
            color=self.TEXT,
            fontsize=11,
        )

        axes.set_ylabel(data["unit"] or "")
        axes.set_xticks(positions)
        axes.set_xticklabels(
            self._short_date_labels(dates),
            rotation=35,
            ha="right",
        )

    def _add_nutrient_trends(self, report):
        panel, layout = self._create_panel(
            "Nutrient Trends"
        )

        nutrient_trends = report["nutrient_trends"]
        energy_names = {
            "energy",
            "calories",
            "energy (kcal)",
            "calories (kcal)",
        }
        additional_nutrients = {
            name: data
            for name, data in nutrient_trends.items()
            if str(name).strip().casefold() not in energy_names
        }
        chart_nutrient_trends = {}
        unavailable_trends = []
        for name, data in additional_nutrients.items():
            has_complete_daily_measurement = any(
                item.get("complete")
                and item.get("has_logged_foods")
                and item.get("total") is not None
                for item in data.get("daily_values", [])
            )
            if has_complete_daily_measurement:
                chart_nutrient_trends[name] = data
            else:
                unavailable_trends.append(name)

        if chart_nutrient_trends:
            chart_container = QWidget()
            chart_grid = QGridLayout(chart_container)
            chart_grid.setContentsMargins(0, 0, 0, 0)
            chart_grid.setHorizontalSpacing(12)
            chart_grid.setVerticalSpacing(12)

            for index, (nutrient_name, data) in enumerate(
                chart_nutrient_trends.items()
            ):
                chart = self._create_chart(
                    lambda axes,
                    name=nutrient_name,
                    values=data: self._draw_nutrient_chart(
                        axes,
                        name,
                        values,
                    ),
                    270,
                )

                chart_grid.addWidget(
                    chart,
                    index // 2,
                    index % 2,
                )

            layout.addWidget(chart_container)

        if unavailable_trends:
            empty_label = QLabel(
                "No complete measurements yet for: "
                + ", ".join(sorted(unavailable_trends, key=str.casefold))
                + ". Partial values and data status remain available below."
            )
            empty_label.setObjectName("emptyStateLabel")
            empty_label.setWordWrap(True)
            layout.addWidget(empty_label)
        elif not chart_nutrient_trends:
            empty_label = QLabel(
                "No additional nutrient trends are available. "
                "Daily energy trends are shown above."
            )
            empty_label.setObjectName("emptyStateLabel")
            empty_label.setWordWrap(True)
            layout.addWidget(empty_label)

        rows = []

        for nutrient_name, data in nutrient_trends.items():
            rows.append([
                nutrient_name,
                self._display_value(data["unit"]),
                self._display_value(data["total"]),
                self._display_value(
                    data["partial_total"],
                    data["unit"],
                ),
                "Complete" if data["complete"] else "Incomplete",
                data["logged_days"],
                data["missing_food_count"],
            ])

        if not rows:
            rows.append(["No nutrient data"] + ["—"] * 6)

        table = self._create_table(
            [
                "Nutrient",
                "Unit",
                "Verified Total",
                "Partial Total",
                "Data Status",
                "Logged Days",
                "Missing Records",
            ],
            rows,
        )

        layout.addWidget(table)

        explanation = QLabel(
            "Only complete daily nutrient measurements are plotted. "
            "Incomplete days are left blank rather than treated as zero."
        )
        explanation.setWordWrap(True)
        explanation.setObjectName("explanationLabel")

        layout.addWidget(explanation)
        self.content_layout.addWidget(panel)

    # --------------------------------------------------
    # Meal distribution
    # --------------------------------------------------

    def _draw_meal_food_count_chart(self, axes, meal_data):
        meal_names = [
            name.replace("_", " ").title()
            for name in meal_data
        ]

        counts = [
            data["food_count"]
            for data in meal_data.values()
        ]

        if not any(counts):
            self._show_chart_message(
                axes,
                "No logged meals available.",
            )
            return

        positions = list(range(len(meal_names)))

        axes.bar(
            positions,
            counts,
            color=self.ACCENT,
            width=0.58,
        )

        axes.set_title(
            "Foods Logged by Meal",
            color=self.TEXT,
        )
        axes.set_ylabel("Food entries")
        axes.set_xticks(positions)
        axes.set_xticklabels(meal_names)

    def _draw_meal_energy_chart(self, axes, meal_data):
        meal_names = [
            name.replace("_", " ").title()
            for name in meal_data
        ]

        verified_energy = [
            (
                data["energy_total"]
                if data["energy_complete"]
                else None
            )
            for data in meal_data.values()
        ]

        if not any(value is not None for value in verified_energy):
            self._show_chart_message(
                axes,
                "No complete meal-energy measurements available.",
            )
            return

        positions = [
            index
            for index, value in enumerate(verified_energy)
            if value is not None
        ]

        values = [
            value
            for value in verified_energy
            if value is not None
        ]

        labels = [
            meal_names[index]
            for index in positions
        ]

        axes.bar(
            positions,
            values,
            color=self.SECONDARY,
            width=0.58,
        )

        axes.set_title(
            "Verified Energy by Meal",
            color=self.TEXT,
        )
        axes.set_ylabel("Energy (kcal)")
        axes.set_xticks(positions)
        axes.set_xticklabels(labels)

    def _add_meal_distribution(self, report):
        panel, layout = self._create_panel(
            "Meal Distribution"
        )

        meal_data = report["meal_distribution"]

        charts = []
        if any(data["food_count"] > 0 for data in meal_data.values()):
            charts.append((
                "foods",
                self._create_chart(
                lambda axes: self._draw_meal_food_count_chart(
                    axes,
                    meal_data,
                ),
                290,
                ),
            ))
        if any(
            data["energy_complete"] and data["energy_total"] is not None
            for data in meal_data.values()
        ):
            charts.append((
                "energy",
                self._create_chart(
                lambda axes: self._draw_meal_energy_chart(
                    axes,
                    meal_data,
                ),
                290,
                ),
            ))

        if charts:
            chart_container = QWidget()
            chart_grid = QGridLayout(chart_container)
            chart_grid.setContentsMargins(0, 0, 0, 0)
            chart_grid.setHorizontalSpacing(12)
            for index, (_kind, chart) in enumerate(charts):
                chart_grid.addWidget(
                    chart,
                    0,
                    index,
                    1,
                    2 if len(charts) == 1 else 1,
                )
            layout.addWidget(chart_container)

        missing_meal_metrics = []
        if not any(data["food_count"] > 0 for data in meal_data.values()):
            missing_meal_metrics.append("No meal entries are available")
        if not any(
            data["energy_complete"] and data["energy_total"] is not None
            for data in meal_data.values()
        ):
            missing_meal_metrics.append(
                "Complete meal-energy measurements are not available yet"
            )
        if missing_meal_metrics:
            empty_label = QLabel(". ".join(missing_meal_metrics) + ".")
            empty_label.setObjectName("emptyStateLabel")
            empty_label.setWordWrap(True)
            layout.addWidget(empty_label)

        rows = []

        for meal_type, data in meal_data.items():
            rows.append([
                meal_type.replace("_", " ").title(),
                data["food_count"],
                data["logged_days"],
                self._display_value(
                    data["energy_total"],
                    "kcal",
                ),
                self._display_value(
                    data["partial_energy_total"],
                    "kcal",
                ),
                (
                    "Complete"
                    if data["energy_complete"]
                    else "Incomplete"
                ),
            ])

        table = self._create_table(
            [
                "Meal",
                "Foods Logged",
                "Logged Days",
                "Verified Energy",
                "Partial Energy",
                "Energy Status",
            ],
            rows,
        )

        layout.addWidget(table)
        self.content_layout.addWidget(panel)

    # --------------------------------------------------
    # Food group trends
    # --------------------------------------------------

    def _draw_food_group_chart(self, axes, group_data):
        names = []
        totals = []

        for group_name, data in group_data.items():
            if not data["available"] or data["total"] is None:
                continue

            names.append(
                group_name.removesuffix("_g")
                .replace("_", " ")
                .title()
            )
            totals.append(data["total"])

        if not totals:
            self._show_chart_message(
                axes,
                "No complete food-group measurements available.",
            )
            return

        positions = list(range(len(names)))

        axes.bar(
            positions,
            totals,
            color=self.ACCENT,
            width=0.62,
        )

        axes.set_title(
            "Verified Food Group Intake",
            color=self.TEXT,
        )
        axes.set_ylabel("Quantity (g)")
        axes.set_xticks(positions)
        axes.set_xticklabels(
            names,
            rotation=30,
            ha="right",
        )

    def _add_food_group_trends(self, report):
        panel, layout = self._create_panel(
            "Food Group Trends"
        )

        group_data = report["food_group_trends"]
        has_complete_groups = any(
            item["available"] and item["total"] is not None
            for item in group_data.values()
        )
        if has_complete_groups:
            layout.addWidget(
                self._create_chart(
                    lambda axes: self._draw_food_group_chart(
                        axes,
                        group_data,
                    ),
                    330,
                )
            )
        else:
            empty_label = QLabel(
                "Food-group trends will appear when complete classified "
                "measurements are available for this date range."
            )
            empty_label.setObjectName("emptyStateLabel")
            empty_label.setWordWrap(True)
            layout.addWidget(empty_label)

        rows = []

        for group_name, data in group_data.items():
            readable_name = (
                group_name.removesuffix("_g")
                .replace("_", " ")
                .title()
            )

            rows.append([
                readable_name,
                data["unit"],
                self._display_value(
                    data["total"],
                    data["unit"],
                ),
                self._display_value(data["available"]),
                data["logged_days"],
                data["complete_logged_days"],
            ])

        if not rows:
            rows.append(["No food-group data"] + ["—"] * 5)

        table = self._create_table(
            [
                "Food Group",
                "Unit",
                "Verified Total",
                "Available",
                "Logged Days",
                "Complete Days",
            ],
            rows,
        )

        layout.addWidget(table)

        explanation = QLabel(
            "Only food groups with complete measurements are included "
            "in the chart. Unavailable measurements are not represented "
            "as zero."
        )
        explanation.setWordWrap(True)
        explanation.setObjectName("explanationLabel")

        layout.addWidget(explanation)
        self.content_layout.addWidget(panel)

    # --------------------------------------------------
    # Data quality
    # --------------------------------------------------

    def _add_data_quality(self, report):
        panel, layout = self._create_panel(
            "Tracking Data Quality"
        )

        quality = report["data_quality"]

        labels = [
            ("Total days", "total_days"),
            ("Days with meals", "days_with_meals"),
            ("Days without meals", "days_without_meals"),
            (
                "Incomplete nutrient days",
                "days_with_incomplete_nutrients",
            ),
            (
                "Incomplete energy days",
                "days_with_incomplete_energy",
            ),
            (
                "Incomplete food-group days",
                "days_with_incomplete_food_groups",
            ),
            (
                "Invalid quantity days",
                "days_with_invalid_quantities",
            ),
            (
                "Invalid meal-type days",
                "days_with_invalid_meal_types",
            ),
            (
                "Invalid food-record days",
                "days_with_invalid_food_records",
            ),
            (
                "Duplicate-entry days",
                "days_with_duplicate_entries",
            ),
        ]

        rows = [
            [label, quality[key]]
            for label, key in labels
        ]

        table = self._create_table(
            ["Quality Check", "Days Affected"],
            rows,
        )

        layout.addWidget(table)

        explanation = QLabel(
            "Incomplete or unavailable nutrient values are not "
            "treated as zero. Partial totals are shown separately "
            "from verified complete totals."
        )
        explanation.setWordWrap(True)
        explanation.setObjectName("explanationLabel")

        layout.addWidget(explanation)
        self.content_layout.addWidget(panel)
