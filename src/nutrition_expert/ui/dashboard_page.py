
import math
from datetime import date, timedelta

from PySide6.QtCore import Qt, QDate, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QIcon
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QDateEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from matplotlib.figure import Figure

from src.nutrition_expert.services.daily_nutrition_summary_service import (
    DailyNutritionSummaryService,
)
from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)
from src.nutrition_expert.services.nutrition_calculator import (
    NutritionCalculator,
)
from src.nutrition_expert.ui.theme import ASSETS_DIR, COLORS
from src.nutrition_expert.ui.chart_canvas import ScrollableFigureCanvas


from src.nutrition_expert.ui.theme import apply_theme


class NutritionProgressRing(QWidget):
    """Paint a compact calorie-goal ring without introducing a chart dependency."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.percentage = None
        self.setMinimumSize(168, 168)
        self.setMaximumSize(190, 190)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def set_progress(self, percentage):
        self.percentage = percentage
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        ring_width = max(10, int(side * 0.085))
        rect = self.rect().adjusted(
            ring_width, ring_width, -ring_width, -ring_width
        )
        painter.setPen(QPen(QColor("#40392F"), ring_width))
        painter.drawArc(rect, 90 * 16, -360 * 16)

        if self.percentage is not None and math.isfinite(self.percentage):
            arc_percent = min(max(self.percentage, 0.0), 100.0)
            painter.setPen(QPen(QColor("#F4B93C"), ring_width,
                                Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            painter.drawArc(rect, 90 * 16, int(-360 * 16 * arc_percent / 100))

        if self.percentage is None:
            value_text = "—"
        elif self.percentage > 100:
            value_text = ">100%"
        else:
            value_text = f"{self.percentage:.0f}%"
        painter.setPen(QColor("#F1EEE9"))
        painter.setFont(QFont(self.font().family(), 23, QFont.Weight.DemiBold))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, value_text)
        painter.end()


class DashboardPage(QWidget):
    """Daily nutrition dashboard for the authenticated user."""

    insights_requested = Signal()

    MACRO_ALIASES = {
        "Protein": ("protein",),
        "Carbohydrates": (
            "carbohydrate",
            "carbohydrates",
            "carbohydrate, by difference",
            "carbohydrate by difference",
        ),
        "Fat": (
            "total lipid (fat)",
            "total lipid",
            "fat",
            "total fat",
        ),
        "Fiber": (
            "fiber, total dietary",
            "total dietary fiber",
            "dietary fiber",
            "fiber",
        ),
    }

    FOOD_GROUP_LABELS = {
        "whole_grains_g": "Whole Grains",
        "pulses_g": "Pulses",
        "fruits_g": "Fruits",
        "vegetables_g": "Vegetables",
        "nuts_g": "Nuts",
        "dairy_g": "Dairy",
        "eggs_g": "Eggs",
        "plant_protein_g": "Plant Protein",
        "fruits_vegetables_g": "Fruits and Vegetables",
    }

    MEAL_LABELS = {
        "breakfast": "Breakfast",
        "lunch": "Lunch",
        "dinner": "Dinner",
        "snack": "Snacks",
    }

    BACKGROUND = COLORS["background"]
    PANEL_BACKGROUND = COLORS["surface"]
    CARD_BACKGROUND = COLORS["card"]
    TEXT_COLOR = COLORS["text"]
    MUTED_COLOR = COLORS["secondary_text"]
    ACCENT_COLOR = COLORS["accent"]
    GRID_COLOR = COLORS["border"]
    BORDER_COLOR = COLORS["border"]

    def __init__(
        self,
        database_manager,
        session_manager,
        parent=None,
    ):
        super().__init__(parent)

        if database_manager is None:
            raise ValueError("A valid database manager is required.")

        if session_manager is None:
            raise ValueError("A valid session manager is required.")

        if not session_manager.is_authenticated():
            raise RuntimeError(
                "An authenticated user is required to view the dashboard."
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

        self.summary_service = DailyNutritionSummaryService(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )
        self.profile_service = UserProfileService(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )
        self.nutrition_calculator = NutritionCalculator()

        self.current_summary = None
        self.last_error = None
        self.stat_cards = {}
        self.weekly_summaries = []

        self.macro_value_labels = {}
        self.food_group_value_labels = {}
        self.meal_sections = {}
        self.chart_canvases = {}
        self.overview_macro_labels = {}

        self._build_ui()
        self.refresh_data()

    # --------------------------------------------------
    # UI CONSTRUCTION
    # --------------------------------------------------

    def _build_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Keep the dashboard focused on the at-a-glance view.
        content_widget = QWidget()
        content_widget.setObjectName("dashboardContent")

        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(20, 12, 20, 14)
        content_layout.setSpacing(10)

        self._build_header(content_layout)
        self.date_status_label = QLabel("")
        self.date_status_label.setObjectName("statusText")
        self.date_status_label.setWordWrap(True)
        self.date_status_label.setMaximumHeight(20)
        content_layout.addWidget(self.date_status_label)
        self._build_stat_cards(content_layout)
        self._build_primary_charts(content_layout)

        scroll_area = QScrollArea()
        scroll_area.setObjectName("dashboardScrollArea")
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarAsNeeded
        )
        content_widget.setMinimumWidth(0)
        content_widget.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Preferred
        )
        scroll_area.setWidget(content_widget)

        root_layout.addWidget(scroll_area)

        apply_theme(self)

    def _build_header(self, root_layout):
        header = QHBoxLayout()
        copy = QVBoxLayout()
        current_user = self.session_manager.get_current_user() or {}
        display_name = str(current_user.get("name") or "there").strip()
        title = QLabel(f"Welcome back, {display_name}!")
        title.setObjectName("dashboardWelcomeTitle")
        title.setWordWrap(True)
        title.setMinimumWidth(0)

        subtitle = QLabel("Your health journey continues...")
        subtitle.setObjectName("dashboardWelcomeSubtitle")
        subtitle.setWordWrap(True)

        copy.addWidget(title)
        copy.addWidget(subtitle)
        header.addLayout(copy, 1)

        date_tools = QHBoxLayout()
        date_tools.setSpacing(8)
        calendar_icon = QSvgWidget(str(ASSETS_DIR / "icons" / "dashboard" / "calendar.svg"))
        calendar_icon.setFixedSize(20, 20)
        self.date_selector = QDateEdit()
        self.date_selector.setObjectName("dashboardDateSelector")
        self.date_selector.setCalendarPopup(True)
        self.date_selector.setDisplayFormat("ddd, MMM d, yyyy")
        self.date_selector.setMinimumWidth(136)
        self.date_selector.setDate(QDate.currentDate())
        self.date_selector.setMaximumDate(QDate.currentDate())
        self.refresh_button = QPushButton()
        self.refresh_button.setObjectName("dashboardRefreshButton")
        self.refresh_button.setIcon(QIcon(str(ASSETS_DIR / "icons" / "dashboard" / "refresh.svg")))
        self.refresh_button.setToolTip("Refresh dashboard")
        self.refresh_button.setFixedSize(38, 38)
        self.refresh_button.clicked.connect(self.refresh_data)
        self.date_selector.dateChanged.connect(self.refresh_data)
        date_tools.addWidget(calendar_icon)
        date_tools.addWidget(self.date_selector)
        date_tools.addWidget(self.refresh_button)
        header.addLayout(date_tools)
        root_layout.addLayout(header)

    def _build_stat_cards(self, root_layout):
        self.stats_grid = QGridLayout()
        self.stats_grid.setContentsMargins(0, 2, 0, 2)
        self.stats_grid.setHorizontalSpacing(12)
        self.stats_grid.setVerticalSpacing(10)

        definitions = (
            ("bmi", "bmi.svg", "BMI", "—", "Profile data unavailable"),
            ("calories", "calories.svg", "Daily Calories", "—", "Target unavailable"),
            ("meals", "meals.svg", "Meals Tracked", "—", "Today"),
            ("streak", "streak.svg", "Streak", "—", "Log meals to build a streak"),
        )
        for key, icon_name, title_text, value_text, detail_text in definitions:
            card = QFrame()
            card.setObjectName("dashboardStatCard")
            card.setMinimumSize(0, 120)
            card_row = QHBoxLayout(card)
            card_row.setContentsMargins(13, 11, 12, 11)
            card_row.setSpacing(10)

            icon_well = QFrame()
            icon_well.setObjectName("dashboardStatIconWell")
            icon_well.setFixedSize(46, 46)
            icon_layout = QHBoxLayout(icon_well)
            icon_layout.setContentsMargins(10, 10, 10, 10)
            icon = QSvgWidget(str(ASSETS_DIR / "icons" / "dashboard" / icon_name))
            icon.setFixedSize(24, 24)
            icon_layout.addWidget(icon)
            card_row.addWidget(icon_well, 0, Qt.AlignmentFlag.AlignTop)

            layout = QVBoxLayout()
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(3)

            title = QLabel(title_text)
            title.setObjectName("dashboardStatTitle")
            value = QLabel(value_text)
            value.setObjectName("dashboardStatValue")
            detail = QLabel(detail_text)
            detail.setObjectName("dashboardStatDetail")
            detail.setWordWrap(True)

            layout.addWidget(title)
            layout.addWidget(value)
            progress_bar = None
            if key == "calories":
                progress_bar = QProgressBar()
                progress_bar.setObjectName("dashboardCalorieProgressBar")
                progress_bar.setRange(0, 100)
                progress_bar.setTextVisible(False)
                progress_bar.setFixedHeight(8)
                progress_bar.hide()
                layout.addWidget(progress_bar)
            layout.addWidget(detail)
            layout.addStretch(1)
            card_row.addLayout(layout, 1)
            self.stat_cards[key] = {
                "frame": card,
                "icon": icon_well,
                "title": title,
                "value": value,
                "detail": detail,
                "progress": progress_bar,
            }

        self._arrange_stat_cards(2)
        root_layout.addLayout(self.stats_grid)

    def _arrange_stat_cards(self, columns):
        while self.stats_grid.count():
            self.stats_grid.takeAt(0)
        for index, card_data in enumerate(self.stat_cards.values()):
            self.stats_grid.addWidget(
                card_data["frame"], index // columns, index % columns
            )
        for column in range(4):
            self.stats_grid.setColumnStretch(column, 1 if column < columns else 0)

    def _build_primary_charts(self, root_layout):
        row = QGridLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setHorizontalSpacing(12)
        row.setVerticalSpacing(10)
        self.charts_grid = row

        overview = QFrame()
        overview.setObjectName("dashboardPrimaryChartCard")
        overview_layout = QVBoxLayout(overview)
        overview_layout.setContentsMargins(15, 12, 15, 12)
        overview_layout.setSpacing(6)
        overview_heading = QHBoxLayout()
        overview_icon = QSvgWidget(str(ASSETS_DIR / "icons" / "dashboard" / "overview.svg"))
        overview_icon.setObjectName("dashboardPanelIcon")
        overview_icon.setFixedSize(26, 26)
        overview_title = QLabel("Nutrition Overview")
        overview_title.setObjectName("dashboardPrimaryChartTitle")
        details_button = QPushButton("View Details  →")
        details_button.setObjectName("dashboardLinkButton")
        details_button.clicked.connect(self.insights_requested.emit)
        overview_heading.addWidget(overview_icon)
        overview_heading.addWidget(overview_title)
        overview_heading.addStretch(1)
        overview_heading.addWidget(details_button)
        overview_layout.addLayout(overview_heading)

        ring_row = QHBoxLayout()
        ring_row.setSpacing(12)
        ring_group = QVBoxLayout()
        ring_group.setSpacing(4)
        self.progress_ring = NutritionProgressRing()
        self.progress_ring.setMinimumSize(144, 144)
        self.progress_ring.setMaximumSize(156, 156)
        ring_group.addWidget(self.progress_ring, 0, Qt.AlignmentFlag.AlignHCenter)
        goal_label = QLabel("Daily Goal")
        goal_label.setObjectName("dashboardRingLabel")
        goal_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.goal_status_label = QLabel("Log meals to see progress")
        self.goal_status_label.setObjectName("dashboardRingStatus")
        self.goal_status_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.goal_status_label.setWordWrap(True)
        ring_group.addWidget(goal_label)
        ring_group.addWidget(self.goal_status_label)
        ring_row.addLayout(ring_group)

        divider = QFrame()
        divider.setObjectName("dashboardOverviewDivider")
        divider.setFixedWidth(1)
        ring_row.addWidget(divider)

        details = QVBoxLayout()
        details.setSpacing(8)
        for macro in ("Protein", "Carbohydrates", "Fat", "Fiber"):
            macro_line = QLabel(f"{macro}  ·  —")
            macro_line.setObjectName("dashboardMacroDetail")
            macro_line.setWordWrap(True)
            self.overview_macro_labels[macro] = macro_line
            details.addWidget(macro_line)
        ring_row.addLayout(details, 1)
        overview_layout.addLayout(ring_row)
        self.overview_card = overview

        weekly = QFrame()
        weekly.setObjectName("dashboardPrimaryChartCard")
        weekly_layout = QVBoxLayout(weekly)
        weekly_layout.setContentsMargins(15, 12, 15, 10)
        weekly_layout.setSpacing(4)
        weekly_heading = QHBoxLayout()
        weekly_icon = QSvgWidget(str(ASSETS_DIR / "icons" / "dashboard" / "weekly.svg"))
        weekly_icon.setObjectName("dashboardPanelIcon")
        weekly_icon.setFixedSize(26, 26)
        weekly_title = QLabel("Weekly Progress")
        weekly_title.setObjectName("dashboardPrimaryChartTitle")
        weekly_heading.addWidget(weekly_icon)
        weekly_heading.addWidget(weekly_title)
        weekly_heading.addStretch(1)
        self.weekly_range_button = QPushButton("This Week")
        self.weekly_range_button.setObjectName("dashboardRangeButton")
        self.weekly_range_button.setEnabled(False)
        weekly_heading.addWidget(self.weekly_range_button)
        weekly_layout.addLayout(weekly_heading)
        self.weekly_subtitle = QLabel("Daily calories · Monday–Sunday")
        self.weekly_subtitle.setObjectName("dashboardStatDetail")
        weekly_layout.addWidget(self.weekly_subtitle)

        figure = Figure(figsize=(4.8, 2.0), dpi=100,
                        facecolor=self.CARD_BACKGROUND)
        self.weekly_canvas = ScrollableFigureCanvas(figure)
        self.weekly_canvas.setMinimumSize(0, 0)
        self.weekly_canvas.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Expanding
        )
        self.weekly_canvas.setMinimumHeight(160)
        self.weekly_canvas.setMaximumHeight(190)
        self.weekly_axes = figure.add_subplot(111)
        self.weekly_figure = figure
        weekly_layout.addWidget(self.weekly_canvas)

        weekly.setMinimumWidth(0)
        self.weekly_card = weekly
        self._arrange_primary_charts(2)
        root_layout.addLayout(row)
        self._draw_weekly_progress([])

    def _arrange_primary_charts(self, columns):
        while self.charts_grid.count():
            self.charts_grid.takeAt(0)
        self.charts_grid.addWidget(self.overview_card, 0, 0)
        self.charts_grid.addWidget(
            self.weekly_card, 0 if columns == 2 else 1,
            1 if columns == 2 else 0,
        )
        self.charts_grid.setColumnStretch(0, 1)
        self.charts_grid.setColumnStretch(1, 1 if columns == 2 else 0)

    def _build_date_controls(self, root_layout):
        panel = QFrame()
        panel.setObjectName("dashboardPanel")

        layout = QHBoxLayout(panel)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(12)

        date_label = QLabel("Summary date")

        self.date_selector = QDateEdit()
        self.date_selector.setObjectName("dashboardDateSelector")
        self.date_selector.setCalendarPopup(True)
        self.date_selector.setDisplayFormat("dd MMM yyyy")
        self.date_selector.setDate(QDate.currentDate())
        self.date_selector.setMaximumDate(QDate.currentDate())

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("dashboardRefreshButton")
        self.refresh_button.clicked.connect(self.refresh_data)

        self.date_selector.dateChanged.connect(self.refresh_data)

        self.date_status_label = QLabel("")
        self.date_status_label.setObjectName("statusText")
        self.date_status_label.setWordWrap(True)

        layout.addWidget(date_label)
        layout.addWidget(self.date_selector)
        layout.addWidget(self.refresh_button)
        layout.addStretch()

        root_layout.addWidget(panel)
        root_layout.addWidget(self.date_status_label)

    # --------------------------------------------------
    # SUMMARY PANELS
    # --------------------------------------------------

    def _build_calorie_panel(self, root_layout):
        panel = QFrame()
        panel.setObjectName("dashboardPanel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel("Daily Calorie Details")
        title.setObjectName("sectionTitle")

        values_layout = QGridLayout()
        values_layout.setHorizontalSpacing(24)
        values_layout.setVerticalSpacing(12)

        self.calorie_target_value = self._create_summary_value(
            "Not available"
        )
        self.calorie_consumed_value = self._create_summary_value(
            "Not available"
        )
        self.calorie_difference_value = self._create_summary_value(
            "Not available"
        )

        values = [
            ("Estimated Target", self.calorie_target_value),
            ("Calories Consumed", self.calorie_consumed_value),
            ("Remaining / Over", self.calorie_difference_value),
        ]

        for index, (label_text, value_label) in enumerate(values):
            item = QVBoxLayout()

            label = QLabel(label_text)
            label.setObjectName("mutedText")

            item.addWidget(label)
            item.addWidget(value_label)
            values_layout.addLayout(item, 0, index)

        self.calorie_percentage_label = QLabel(
            "Progress unavailable"
        )
        self.calorie_percentage_label.setObjectName("mutedText")
        self.calorie_percentage_label.setWordWrap(True)

        self.calorie_status_label = QLabel("")
        self.calorie_status_label.setObjectName("statusText")
        self.calorie_status_label.setWordWrap(True)

        layout.addWidget(title)
        layout.addLayout(values_layout)
        layout.addWidget(self.calorie_percentage_label)
        layout.addWidget(self.calorie_status_label)

        root_layout.addWidget(panel)

    def _build_macronutrient_panel(self, root_layout):
        panel = QFrame()
        panel.setObjectName("dashboardPanel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel("Nutrient Overview")
        title.setObjectName("sectionTitle")

        description = QLabel(
            "Daily totals are displayed only when nutrient information "
            "is complete for all logged foods. Incomplete values are "
            "never interpreted as zero."
        )
        description.setObjectName("mutedText")
        description.setWordWrap(True)

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(12)

        for index, macro_name in enumerate(self.MACRO_ALIASES):
            value_label = QLabel("Unavailable")
            value_label.setObjectName("macroValue")
            value_label.setWordWrap(True)

            self.macro_value_labels[macro_name] = value_label

            item_layout = QVBoxLayout()

            name_label = QLabel(macro_name)
            name_label.setObjectName("mutedText")

            item_layout.addWidget(name_label)
            item_layout.addWidget(value_label)

            grid.addLayout(
                item_layout,
                index // 2,
                index % 2,
            )

        layout.addWidget(title)
        layout.addWidget(description)
        layout.addLayout(grid)

        root_layout.addWidget(panel)

    def _build_meals_panel(self, root_layout):
        panel = QFrame()
        panel.setObjectName("dashboardPanel")

        self.meals_layout = QVBoxLayout(panel)
        self.meals_layout.setContentsMargins(18, 16, 18, 16)
        self.meals_layout.setSpacing(12)

        title = QLabel("Today's Meals")
        title.setObjectName("sectionTitle")
        self.meals_layout.addWidget(title)

        for meal_type, meal_name in self.MEAL_LABELS.items():
            section = self._create_meal_section(meal_name)
            self.meal_sections[meal_type] = section
            self.meals_layout.addWidget(section["frame"])

        root_layout.addWidget(panel)

    def _create_meal_section(self, meal_name):
        frame = QFrame()
        frame.setObjectName("dashboardPanel")

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        title = QLabel(meal_name)
        title.setObjectName("mealName")

        food_label = QLabel("No meals logged.")
        food_label.setObjectName("mutedText")
        food_label.setWordWrap(True)
        food_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse
        )

        count_label = QLabel("0 foods")
        count_label.setObjectName("mutedText")

        layout.addWidget(title)
        layout.addWidget(food_label)
        layout.addWidget(count_label)

        return {
            "frame": frame,
            "food_label": food_label,
            "count_label": count_label,
        }

    def _build_food_groups_panel(self, root_layout):
        panel = QFrame()
        panel.setObjectName("dashboardPanel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title = QLabel("Food Group Overview")
        title.setObjectName("sectionTitle")

        description = QLabel(
            "Food-group quantities depend on the database's "
            "available food classifications."
        )
        description.setObjectName("mutedText")
        description.setWordWrap(True)

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)

        for index, (key, label_text) in enumerate(
            self.FOOD_GROUP_LABELS.items()
        ):
            item_layout = QVBoxLayout()

            name_label = QLabel(label_text)
            name_label.setObjectName("mutedText")

            value_label = QLabel("Unavailable")
            value_label.setObjectName("macroValue")
            value_label.setWordWrap(True)

            self.food_group_value_labels[key] = value_label

            item_layout.addWidget(name_label)
            item_layout.addWidget(value_label)

            grid.addLayout(
                item_layout,
                index // 3,
                index % 3,
            )

        self.food_group_status_label = QLabel("")
        self.food_group_status_label.setObjectName("statusText")
        self.food_group_status_label.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(description)
        layout.addLayout(grid)
        layout.addWidget(self.food_group_status_label)

        root_layout.addWidget(panel)

    # --------------------------------------------------
    # CHARTS
    # --------------------------------------------------

    def _build_charts_panel(self, root_layout):
        panel = QFrame()
        panel.setObjectName("dashboardPanel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel("Additional Nutrition Insights")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        description = QLabel(
            "Visual summaries of your logged nutrition data. "
            "Unavailable or incomplete measurements are not treated as zero."
        )
        description.setObjectName("mutedText")
        description.setWordWrap(True)
        layout.addWidget(description)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)

        chart_definitions = [
            ("macros", "Macronutrient Intake"),
            ("meals", "Meal Distribution"),
            ("food_groups", "Food Group Intake"),
        ]

        for index, (key, chart_title) in enumerate(chart_definitions):
            chart_frame = QFrame()
            chart_frame.setObjectName("dashboardChartCard")
            chart_frame.setMinimumWidth(0)

            chart_layout = QVBoxLayout(chart_frame)
            chart_layout.setContentsMargins(10, 10, 10, 10)
            chart_layout.setSpacing(6)

            chart_label = QLabel(chart_title)
            chart_label.setObjectName("mealName")
            chart_layout.addWidget(chart_label)

            figure = Figure(
                figsize=(6, 3.1),
                dpi=100,
                facecolor=self.PANEL_BACKGROUND,
            )

            canvas = ScrollableFigureCanvas(figure)
            canvas.setMinimumHeight(260)
            canvas.setSizePolicy(
                QSizePolicy.Expanding,
                QSizePolicy.Fixed,
            )
            canvas.setFixedHeight(280)

            axes = figure.add_subplot(111)
            self._style_axes(axes)

            chart_layout.addWidget(canvas)

            self.chart_canvases[key] = {
                "figure": figure,
                "canvas": canvas,
                "axes": axes,
            }

            grid.addWidget(
                chart_frame,
                index // 2,
                index % 2,
            )

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        layout.addLayout(grid)
        root_layout.addWidget(panel)

    def _build_quality_panel(self, root_layout):
        self.quality_panel = QFrame()
        self.quality_panel.setObjectName("dashboardPanel")

        layout = QVBoxLayout(self.quality_panel)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)

        title = QLabel("Data Quality and Notices")
        title.setObjectName("sectionTitle")

        self.quality_messages_label = QLabel("")
        self.quality_messages_label.setObjectName("warningText")
        self.quality_messages_label.setWordWrap(True)
        self.quality_messages_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse
        )

        layout.addWidget(title)
        layout.addWidget(self.quality_messages_label)

        self.quality_panel.hide()
        root_layout.addWidget(self.quality_panel)

    # --------------------------------------------------
    # CHART HELPERS
    # --------------------------------------------------

    def _style_axes(self, axes):
        axes.set_facecolor(self.PANEL_BACKGROUND)
        axes.tick_params(colors=self.MUTED_COLOR, labelsize=8)
        axes.xaxis.label.set_color(self.MUTED_COLOR)
        axes.yaxis.label.set_color(self.MUTED_COLOR)

        for spine in axes.spines.values():
            spine.set_color(self.GRID_COLOR)

        axes.grid(
            axis="y",
            color=self.GRID_COLOR,
            linestyle="--",
            linewidth=0.6,
            alpha=0.7,
        )
        axes.set_axisbelow(True)

    def _prepare_chart(self, key):
        chart = self.chart_canvases[key]
        axes = chart["axes"]
        axes.clear()
        self._style_axes(axes)
        return chart, axes

    def _show_chart_message(self, key, message):
        chart, axes = self._prepare_chart(key)

        axes.text(
            0.5,
            0.5,
            message,
            horizontalalignment="center",
            verticalalignment="center",
            color=self.MUTED_COLOR,
            fontsize=9,
            transform=axes.transAxes,
            wrap=True,
        )

        axes.set_xticks([])
        axes.set_yticks([])

        chart["figure"].tight_layout()
        chart["canvas"].draw()

    def _draw_calorie_chart(self, result):
        chart, axes = self._prepare_chart("calories")

        progress = result.get("daily_calorie_progress", {})
        if not isinstance(progress, dict):
            progress = {}

        target = progress.get("daily_target")
        consumed = progress.get("consumed")

        if (
            not self._is_valid_number(target)
            or not self._is_valid_number(consumed)
            or target <= 0
            or consumed < 0
        ):
            self._show_chart_message(
                "calories",
                "Verified calorie information is unavailable.",
            )
            return

        axes.barh(
            ["Target", "Consumed"],
            [target, consumed],
            color=[self.GRID_COLOR, self.ACCENT_COLOR],
            height=0.48,
        )

        axes.set_xlabel("Energy (kcal)")
        axes.set_xlim(left=0)
        axes.invert_yaxis()

        chart["figure"].tight_layout()
        chart["canvas"].draw()

    def _draw_macro_chart(self, result):
        chart, axes = self._prepare_chart("macros")

        daily_totals = result.get("daily_totals", {})
        if not isinstance(daily_totals, dict):
            daily_totals = {}

        normalized = {
            self._normalize_name(name): data
            for name, data in daily_totals.items()
        }

        labels = []
        values = []

        for display_name, aliases in self.MACRO_ALIASES.items():
            nutrient_data = None

            for alias in aliases:
                nutrient_data = normalized.get(
                    self._normalize_name(alias)
                )
                if nutrient_data is not None:
                    break

            if not isinstance(nutrient_data, dict):
                continue

            if not nutrient_data.get("complete", False):
                continue

            value = nutrient_data.get("total")

            if not self._is_valid_number(value) or value < 0:
                continue

            labels.append(display_name)
            values.append(value)

        if not values or not any(value > 0 for value in values):
            self._show_chart_message(
                "macros",
                "No complete macronutrient measurements available.",
            )
            return

        axes.bar(
            labels,
            values,
            color=self.ACCENT_COLOR,
            width=0.58,
        )

        axes.set_ylabel("Amount (g)")
        axes.tick_params(axis="x", rotation=15)

        chart["figure"].tight_layout()
        chart["canvas"].draw()

    def _draw_meal_chart(self, result):
        chart, axes = self._prepare_chart("meals")

        meal_breakdown = result.get("meal_breakdown", {})
        if not isinstance(meal_breakdown, dict):
            meal_breakdown = {}

        labels = []
        counts = []

        for meal_type, display_name in self.MEAL_LABELS.items():
            meal_data = meal_breakdown.get(meal_type, {})
            if not isinstance(meal_data, dict):
                continue

            count = meal_data.get("food_count")

            if not self._is_valid_number(count) or count < 0:
                continue

            labels.append(display_name)
            counts.append(count)

        if not labels or not any(counts):
            self._show_chart_message(
                "meals",
                "No meals logged for this date.",
            )
            return

        axes.bar(
            labels,
            counts,
            color=self.ACCENT_COLOR,
            width=0.58,
        )

        axes.set_ylabel("Number of foods")
        axes.tick_params(axis="x", rotation=15)
        axes.set_ylim(bottom=0)

        chart["figure"].tight_layout()
        chart["canvas"].draw()

    def _draw_food_group_chart(self, result):
        chart, axes = self._prepare_chart("food_groups")

        food_groups = result.get("food_group_totals", {})
        if not isinstance(food_groups, dict):
            food_groups = {}

        labels = []
        values = []

        for key, display_name in self.FOOD_GROUP_LABELS.items():
            group_data = food_groups.get(key)

            if not isinstance(group_data, dict):
                continue

            if not group_data.get("available", False):
                continue

            value = group_data.get("total")

            if not self._is_valid_number(value) or value < 0:
                continue

            labels.append(display_name)
            values.append(value)

        if not values or not any(value > 0 for value in values):
            self._show_chart_message(
                "food_groups",
                "No verified food-group measurements available.",
            )
            return

        axes.barh(
            labels,
            values,
            color=self.ACCENT_COLOR,
            height=0.58,
        )

        axes.set_xlabel("Quantity (g)")
        axes.invert_yaxis()

        chart["figure"].tight_layout()
        chart["canvas"].draw()

    def _update_charts(self, result):
        self._draw_macro_chart(result)
        self._draw_meal_chart(result)
        self._draw_food_group_chart(result)

    def _reset_charts(self):
        for key in self.chart_canvases:
            self._show_chart_message(
                key,
                "Dashboard chart data is unavailable.",
            )

    # --------------------------------------------------
    # LOADING
    # --------------------------------------------------

    def refresh_data(self, *_args):
        """Load the selected date's summary."""

        self.refresh_button.setEnabled(False)
        self.date_status_label.setVisible(True)
        self.date_status_label.setText(
            "Loading your daily nutrition summary..."
        )

        self.last_error = None

        try:
            selected_date = self.date_selector.date().toString(
                "yyyy-MM-dd"
            )

            result = self.summary_service.get_daily_summary(
                user_id=self.current_user_id,
                meal_date=selected_date,
            )

            if not isinstance(result, dict):
                raise TypeError(
                    "The daily summary service returned an invalid result."
                )

            self.current_summary = result

            self._update_calorie_progress(result)
            self._update_overview_macros(result)
            self._update_at_a_glance(result, selected_date)
            self.weekly_summaries = self._load_weekly_summaries(
                date.fromisoformat(selected_date), result
            )
            self._draw_weekly_progress(self.weekly_summaries)
            self.weekly_subtitle.setText(
                f"Daily calories · week of "
                f"{self.weekly_summaries[0]['date'].strftime('%d %b')}"
                if self.weekly_summaries
                else "Daily calories · Monday–Sunday"
            )

            self.date_status_label.setText("")
            self.date_status_label.setVisible(False)

        except Exception as error:
            self.current_summary = None
            self.last_error = str(error)
            self._reset_dashboard()
            self._update_at_a_glance({}, None)
            self.weekly_summaries = []
            self._draw_weekly_progress([])

            self.date_status_label.setText(
                f"Unable to load dashboard data: {error}"
            )
            self.date_status_label.setVisible(True)

        finally:
            self.refresh_button.setEnabled(True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "stats_grid") and self.stats_grid is not None:
            columns = 4 if self.width() >= 1120 else 2
            self._arrange_stat_cards(columns)
        if hasattr(self, "charts_grid") and self.charts_grid is not None:
            columns = 2 if self.width() >= 840 else 1
            self._arrange_primary_charts(columns)

    def _update_at_a_glance(self, result, selected_date):
        profile = None
        try:
            profile = self.profile_service.get_profile(self.current_user_id)
        except Exception:
            profile = None

        bmi_card = self.stat_cards["bmi"]
        if isinstance(profile, dict):
            try:
                bmi = self.nutrition_calculator.calculate_bmi(
                    float(profile["weight_kg"]), float(profile["height_cm"])
                )
                category = self.nutrition_calculator.get_bmi_category(bmi)
                category_labels = {
                    "underweight": "Below healthy range",
                    "normal_weight": "Healthy range",
                    "overweight": "Above healthy range",
                    "obesity_range": "Above healthy range",
                }
                bmi_card["value"].setText(f"{bmi:.1f}")
                bmi_card["detail"].setText(category_labels[category])
                bmi_card["detail"].setProperty(
                    "healthy", category == "normal_weight"
                )
            except (KeyError, TypeError, ValueError, OverflowError):
                bmi_card["value"].setText("—")
                bmi_card["detail"].setText("Complete your profile")
                bmi_card["detail"].setProperty("healthy", False)
        else:
            bmi_card["value"].setText("—")
            bmi_card["detail"].setText("Profile data unavailable")
            bmi_card["detail"].setProperty("healthy", False)

        progress = result.get("daily_calorie_progress", {})
        if not isinstance(progress, dict):
            progress = {}
        consumed = progress.get("consumed")
        target = progress.get("daily_target")
        calorie_card = self.stat_cards["calories"]
        calorie_bar = calorie_card["progress"]
        percentage = progress.get("percentage_consumed")
        if (
            self._is_valid_number(percentage)
            and self._is_valid_number(target)
            and target > 0
        ):
            calorie_bar.setValue(min(100, max(0, round(percentage))))
            calorie_bar.show()
        else:
            calorie_bar.hide()
        if self._is_valid_number(consumed) and consumed >= 0:
            calorie_card["value"].setText(f"{consumed:,.0f}")
            calorie_card["detail"].setText(
                f"Target: {target:,.0f} kcal" if self._is_valid_number(target)
                else "Daily intake · kcal"
            )
        else:
            calorie_card["value"].setText("—")
            if self._is_valid_number(target) and target > 0:
                calorie_card["detail"].setText(
                    f"Target: {target:,.0f} kcal · no verified intake"
                )
            else:
                calorie_card["detail"].setText(
                    "Verified intake unavailable"
                    if progress.get("status") == "incomplete_nutrient_data"
                    else "No verified intake yet"
                )

        selected_day = None
        try:
            selected_day = date.fromisoformat(selected_date)
        except (TypeError, ValueError):
            pass
        meals_card = self.stat_cards["meals"]
        count = result.get("food_count")
        if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
            meals_card["value"].setText(str(count))
            meals_card["detail"].setText(
                "Today" if selected_day == date.today()
                else selected_day.strftime("%a, %d %b") if selected_day
                else "Selected day"
            )
        else:
            meals_card["value"].setText("—")
            meals_card["detail"].setText("Meal data unavailable")

        streak_card = self.stat_cards["streak"]
        try:
            streak = self._get_current_streak()
        except Exception:
            streak = None
        if streak is None:
            streak_card["value"].setText("—")
            streak_card["detail"].setText("Activity history unavailable")
        elif streak == 0:
            streak_card["value"].setText("0")
            streak_card["detail"].setText("Log a meal to start a streak")
        else:
            streak_card["value"].setText(str(streak))
            streak_card["detail"].setText("consecutive days")

        percentage = progress.get("percentage_consumed")
        available = (
            self._is_valid_number(percentage)
            and self._is_valid_number(target)
            and target > 0
        )
        self.progress_ring.set_progress(float(percentage) if available else None)
        if not available:
            self.goal_status_label.setText(
                "Log meals to see progress" if progress.get("status") == "no_meals_logged"
                else "Verified calorie progress unavailable"
            )
        elif percentage > 100:
            self.goal_status_label.setText("Over daily calorie target")
        elif percentage >= 80:
            self.goal_status_label.setText("Close to your daily target")
        else:
            self.goal_status_label.setText("Progress toward daily target")

    def _update_overview_macros(self, result):
        totals = result.get("daily_totals", {}) or {}
        normalized = {self._normalize_name(name): value
                      for name, value in totals.items()}
        for display, aliases in self.MACRO_ALIASES.items():
            data = next((normalized.get(self._normalize_name(alias))
                         for alias in aliases
                         if normalized.get(self._normalize_name(alias)) is not None), None)
            if isinstance(data, dict) and data.get("complete") and \
                    self._is_valid_number(data.get("total")):
                text = f"{display}  ·  {data['total']:,.1f} {data.get('unit', 'g')}"
            else:
                text = f"{display}  ·  Incomplete"
            self.overview_macro_labels[display].setText(text)

    def _get_current_streak(self):
        authorized_user_id = self.session_manager.authorize_user(
            self.current_user_id
        )
        connection = self.database_manager.get_connection()
        try:
            rows = connection.execute(
                """
                SELECT DISTINCT meal_date
                FROM meal_logs
                WHERE user_id = ? AND meal_date <= ?
                ORDER BY meal_date DESC
                """,
                (authorized_user_id, date.today().isoformat()),
            ).fetchall()
        finally:
            connection.close()

        activity_dates = set()
        for row in rows:
            try:
                activity_dates.add(date.fromisoformat(row[0]))
            except (TypeError, ValueError):
                return None
        if not activity_dates:
            return 0

        today = date.today()
        current = today if today in activity_dates else today - timedelta(days=1)
        if current not in activity_dates:
            return 0

        streak = 0
        while current in activity_dates:
            streak += 1
            current -= timedelta(days=1)
        return streak

    def _load_weekly_summaries(self, selected_day, selected_summary=None):
        week_start = selected_day - timedelta(days=selected_day.weekday())
        summaries = []
        for offset in range(7):
            current_day = week_start + timedelta(days=offset)
            if current_day > date.today():
                summaries.append({"date": current_day, "consumed": None, "target": None})
                continue
            try:
                if current_day == selected_day and isinstance(selected_summary, dict):
                    result = selected_summary
                else:
                    result = self.summary_service.get_daily_summary(
                        user_id=self.current_user_id,
                        meal_date=current_day.isoformat(),
                    )
                progress = result.get("daily_calorie_progress", {})
                if not isinstance(progress, dict):
                    progress = {}
                consumed = progress.get("consumed")
                target = progress.get("daily_target")
                if not self._is_valid_number(consumed) or consumed < 0:
                    consumed = None
                if not self._is_valid_number(target) or target <= 0:
                    target = None
                summaries.append({
                    "date": current_day,
                    "consumed": consumed,
                    "target": target,
                })
            except Exception:
                summaries.append({"date": current_day, "consumed": None, "target": None})
        return summaries

    def _draw_weekly_progress(self, summaries):
        axes = self.weekly_axes
        axes.clear()
        axes.set_facecolor(self.CARD_BACKGROUND)
        axes.tick_params(colors="#AAA49A", labelsize=9)
        for spine in axes.spines.values():
            spine.set_visible(False)
        axes.set_axisbelow(True)

        labels = [summary["date"].strftime("%a") for summary in summaries]
        if not summaries:
            axes.text(0.5, 0.5, "Weekly calorie data unavailable",
                      ha="center", va="center", color="#AAA49A",
                      transform=axes.transAxes, fontsize=10)
            axes.set_xticks([])
            axes.set_yticks([])
        else:
            positions = list(range(len(summaries)))
            axes.set_xticks(positions, labels)
            valid = [
                (index, summary["consumed"])
                for index, summary in enumerate(summaries)
                if self._is_valid_number(summary.get("consumed"))
            ]
            if not valid:
                axes.set_xlim(-0.6, 6.6)
                axes.set_ylim(0, 1)
                axes.set_yticks([])
                axes.text(0.5, 0.52, "Log meals to see weekly progress",
                          ha="center", va="center", color="#AAA49A",
                          transform=axes.transAxes, fontsize=10)
            else:
                axes.grid(axis="y", color="#40392F", linewidth=0.7, alpha=0.75)
                axes.set_ylabel("kcal", color="#AAA49A", fontsize=9)
                indices, amounts = zip(*valid)
                axes.bar(indices, amounts, color="#F4B93C", width=0.56)
                axes.relim()
                axes.autoscale_view(scalex=False, scaley=True)
                axes.set_ylim(bottom=0)
                targets = [
                    summary.get("target") for summary in summaries
                    if self._is_valid_number(summary.get("target"))
                ]
                if targets:
                    target = targets[0]
                    axes.axhline(target, color="#8D7956", linewidth=1.2,
                                 linestyle=(0, (4, 3)), label="Daily target")
                    axes.legend(frameon=False, labelcolor="#AAA49A",
                                fontsize=8, loc="upper left")
                axes.set_xlim(-0.6, 6.6)
        self.weekly_figure.tight_layout(pad=1.1)
        self.weekly_canvas.draw()

    # --------------------------------------------------
    # CALORIE PROGRESS
    # --------------------------------------------------

    def _update_calorie_progress(self, result):
        progress = result.get("daily_calorie_progress", {})

        if not isinstance(progress, dict):
            progress = {}

        target = progress.get("daily_target")
        consumed = progress.get("consumed")
        percentage = progress.get("percentage_consumed")
        status = progress.get("status", "unknown")
        available = (
            self._is_valid_number(percentage)
            and self._is_valid_number(target)
            and target > 0
        )
        self.progress_ring.set_progress(float(percentage) if available else None)
        if not available:
            self.goal_status_label.setText(
                "Log meals to see progress" if status == "no_meals_logged"
                else "Verified calorie progress unavailable"
            )
        elif percentage > 100:
            self.goal_status_label.setText("Over daily calorie target")
        elif percentage >= 80:
            self.goal_status_label.setText("Close to your daily target")
        else:
            self.goal_status_label.setText("Progress toward daily target")

    # --------------------------------------------------
    # NUTRIENT DISPLAY
    # --------------------------------------------------

    def _update_macronutrients(self, result):
        daily_totals = result.get("daily_totals", {})

        if not isinstance(daily_totals, dict):
            daily_totals = {}

        normalized_totals = {
            self._normalize_name(name): data
            for name, data in daily_totals.items()
        }

        for display_name, aliases in self.MACRO_ALIASES.items():
            value_label = self.macro_value_labels[display_name]
            nutrient_data = None

            for alias in aliases:
                nutrient_data = normalized_totals.get(
                    self._normalize_name(alias)
                )
                if nutrient_data is not None:
                    break

            value_label.setText(
                self._format_nutrient_total(nutrient_data)
            )

    # --------------------------------------------------
    # MEAL DISPLAY
    # --------------------------------------------------

    def _update_meals(self, result):
        meal_breakdown = result.get("meal_breakdown", {})

        if not isinstance(meal_breakdown, dict):
            meal_breakdown = {}

        for meal_type, section in self.meal_sections.items():
            meal_data = meal_breakdown.get(meal_type, {})

            if not isinstance(meal_data, dict):
                meal_data = {}

            foods = meal_data.get("foods", [])

            if not isinstance(foods, list):
                foods = []

            food_count = meal_data.get("food_count", len(foods))

            if not foods:
                section["food_label"].setText("No meals logged.")
            else:
                food_lines = []

                for food in foods:
                    if not isinstance(food, dict):
                        continue

                    food_name = str(
                        food.get("food_name", "Unknown food")
                    )
                    quantity = food.get("quantity_grams")

                    if self._is_valid_number(quantity):
                        quantity_text = f"{quantity:g} g"
                    else:
                        quantity_text = "Quantity unavailable"

                    food_lines.append(
                        f"• {food_name} — {quantity_text}"
                    )

                section["food_label"].setText(
                    "\n".join(food_lines)
                    if food_lines
                    else "Meal information unavailable."
                )

            section["count_label"].setText(
                f"{food_count} food(s) logged"
            )

    # --------------------------------------------------
    # FOOD GROUP DISPLAY
    # --------------------------------------------------

    def _update_food_groups(self, result):
        food_groups = result.get("food_group_totals", {})

        if not isinstance(food_groups, dict):
            food_groups = {}

        for key, value_label in self.food_group_value_labels.items():
            group_data = food_groups.get(key)
            value_label.setText(
                self._format_food_group_total(group_data)
            )

        quality = result.get("food_group_quality", {})

        if not isinstance(quality, dict):
            quality = {}

        if quality.get("measurements_available"):
            self.food_group_status_label.setText(
                "Food-group measurements are available for "
                "the logged entries."
            )
        else:
            self.food_group_status_label.setText(
                "Food-group measurements are unavailable or incomplete "
                "because some food classifications or meal records "
                "could not be verified."
            )

    # --------------------------------------------------
    # DATA QUALITY
    # --------------------------------------------------

    def _update_quality_messages(self, result):
        messages = []

        quality = result.get("data_quality", {})

        if not isinstance(quality, dict):
            quality = {}

        if not quality.get("has_logged_foods", False):
            messages.append(
                "No meals have been logged for the selected date."
            )

        if not quality.get("quantities_valid", True):
            messages.append(
                "One or more meal quantities are invalid."
            )

        if not quality.get("meal_types_valid", True):
            messages.append(
                "One or more meal entries have an invalid meal type."
            )

        if not quality.get("food_records_valid", True):
            messages.append(
                "One or more logged food records could not be matched "
                "to the food database."
            )

        if quality.get("duplicate_entries_detected", False):
            messages.append(
                "Duplicate meal entries were detected. "
                "Review your meal log."
            )

        if not quality.get(
            "food_group_classification_complete",
            True,
        ):
            messages.append(
                "Some logged foods do not yet have a verified "
                "food-group classification."
            )

        if not messages:
            self.quality_messages_label.setText(
                "No data-quality issues were reported."
            )
            self.quality_panel.show()
            return

        self.quality_messages_label.setText(
            "\n\n".join(
                f"• {message}"
                for message in messages
            )
        )

        self.quality_panel.show()

    # --------------------------------------------------
    # RESET
    # --------------------------------------------------

    def _reset_dashboard(self):
        self.progress_ring.set_progress(None)
        self.goal_status_label.setText("Nutrition progress unavailable")
        self._draw_weekly_progress([])

    # --------------------------------------------------
    # DISPLAY HELPERS
    # --------------------------------------------------

    @staticmethod
    def _create_summary_value(initial_text):
        label = QLabel(initial_text)
        label.setObjectName("summaryValue")
        label.setWordWrap(True)
        return label

    @staticmethod
    def _normalize_name(value):
        return " ".join(
            str(value).strip().casefold().split()
        )

    @staticmethod
    def _is_valid_number(value):
        if isinstance(value, bool):
            return False

        if not isinstance(value, (int, float)):
            return False

        return math.isfinite(value)

    @classmethod
    def _format_calories(cls, value):
        if not cls._is_valid_number(value):
            return "Unavailable"

        return f"{value:,.0f} kcal"

    @classmethod
    def _format_nutrient_total(cls, nutrient_data):
        if not isinstance(nutrient_data, dict):
            return "Unavailable"

        if not nutrient_data.get("complete", False):
            return "Incomplete"

        total = nutrient_data.get("total")
        unit = nutrient_data.get("unit")

        if not cls._is_valid_number(total):
            return "Unavailable"

        if isinstance(total, float):
            amount_text = f"{total:.2f}".rstrip("0").rstrip(".")
        else:
            amount_text = str(total)

        if unit:
            return f"{amount_text} {unit}"

        return amount_text

    @classmethod
    def _format_food_group_total(cls, group_data):
        if not isinstance(group_data, dict):
            return "Unavailable"

        if not group_data.get("available", False):
            return "Unavailable"

        total = group_data.get("total")
        unit = group_data.get("unit", "g")

        if not cls._is_valid_number(total):
            return "Unavailable"

        return f"{total:,.1f} {unit}"
