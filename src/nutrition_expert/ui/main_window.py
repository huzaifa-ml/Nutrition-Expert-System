
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QMenu,
    QLabel, QPushButton, QStackedWidget, QFrame, QScrollArea
)

from src.nutrition_expert.ui.theme import apply_theme, application_icon
from src.nutrition_expert.ui.theme import ASSETS_DIR
from src.nutrition_expert.ui.notification_sounds import NotificationSoundManager

class MainWindow(QMainWindow):

    logout_requested = Signal()

    _PAGE_ATTRIBUTES = {
        "dashboard_page": "dashboard",
        "nutrition_insights_page": "insights",
        "profile_page": "profiles",
        "food_database_page": "foods",
        "meal_tracking_page": "meals",
        "daily_meal_log_page": "meal_log",
        "meal_planner_page": "planner",
        "recommendations_page": "recommendations",
        "reports_page": "reports",
    }
    _PAGE_ATTRIBUTE_FOR_ID = {
        page_id: attribute for attribute, page_id in _PAGE_ATTRIBUTES.items()
    }

    def __init__(
        self,
        database_manager,
        session_manager,
        authentication_service,
    ):
        super().__init__()

        if database_manager is None:
            raise ValueError("Database manager is required.")
        if session_manager is None:
            raise ValueError("Session manager is required.")
        if authentication_service is None:
            raise ValueError("Authentication service is required.")
        if not session_manager.is_authenticated():
            raise RuntimeError(
                "An authenticated user is required to open the application."
            )

        self.database_manager = database_manager
        self.session_manager = session_manager
        self.authentication_service = authentication_service

        self.setWindowTitle("Nutrition Expert System")
        self.setWindowIcon(application_icon())
        self.setMinimumSize(1050, 700)
        self.resize(1440, 900)

        self.navigation_buttons = {}
        self.navigation_icons = {}
        self.page_indices = {}
        self.sidebar_mode = "expanded"
        self._page_factories = {}
        self._page_widgets = {}
        self._page_initialized = set()

        self.setup_ui()
        self.apply_styles()

    def __getattr__(self, name):
        """Lazily resolve page attributes for callers that use page APIs."""

        page_id = self._PAGE_ATTRIBUTES.get(name)
        if page_id is not None and page_id in self.__dict__.get(
            "_page_factories", {}
        ):
            self._ensure_page_initialized(page_id)
            return self.__dict__.get(name)
        raise AttributeError(name)

    # --------------------------------------------------
    # MAIN INTERFACE
    # --------------------------------------------------

    def setup_ui(self):

        central_widget = QWidget()
        central_widget.setObjectName("applicationRoot")
        self.setCentralWidget(central_widget)

        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.create_app_header()
        root_layout.addWidget(self.app_header)

        body = QWidget()
        self.main_layout = QHBoxLayout(body)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.create_sidebar()
        self.create_content_area()

        self.main_layout.addWidget(self.sidebar)
        self.main_layout.addWidget(self.content_container, 1)
        root_layout.addWidget(body, 1)

    def create_app_header(self):
        self.app_header = QFrame()
        self.app_header.setObjectName("appHeader")
        self.app_header.setMinimumHeight(78)
        header_layout = QHBoxLayout(self.app_header)
        header_layout.setContentsMargins(26, 10, 26, 10)
        header_layout.setSpacing(14)

        mark = QSvgWidget(str(ASSETS_DIR / "images" / "branding" / "nutrition-apple.svg"))
        mark.setObjectName("appHeaderLogo")
        mark.setFixedSize(44, 44)
        app_name = QLabel("Nutrition Expert System")
        app_name.setObjectName("appHeaderTitle")

        current_user = self.session_manager.get_current_user() or {}
        display_name = str(current_user.get("name") or "User").strip()
        words = [word for word in display_name.split() if word]
        initials = (
            words[0][0] + words[-1][0]
            if len(words) > 1
            else words[0][0] if words else "U"
        )
        initials = initials.upper() or "U"
        avatar = QLabel(initials)
        avatar.setObjectName("userAvatar")
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setFixedSize(46, 46)
        self.user_label = QLabel(display_name)
        self.user_label.setObjectName("userLabel")

        self.account_menu = QMenu(self)
        self.notification_sounds_action = self.account_menu.addAction(
            "Notification Sounds"
        )
        self.notification_sounds_action.setCheckable(True)
        self.notification_sounds_action.setChecked(
            NotificationSoundManager.is_enabled()
        )
        self.notification_sounds_action.toggled.connect(
            NotificationSoundManager.set_enabled
        )
        self.account_menu.addSeparator()
        logout_action = self.account_menu.addAction("Log Out")
        logout_action.triggered.connect(self.handle_logout)
        self.logout_button = QPushButton()
        self.logout_button.setObjectName("accountMenuButton")
        self.logout_button.setIcon(self.get_navigation_icon("account-chevron", False))
        self.logout_button.setIconSize(QSize(16, 16))
        self.logout_button.setMenu(self.account_menu)
        self.logout_button.setAccessibleName("Account options")
        self.logout_button.setToolTip("Account options")
        self.logout_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.logout_button.setFixedSize(36, 38)

        header_layout.addWidget(mark)
        header_layout.addWidget(app_name)
        header_layout.addStretch(1)
        header_layout.addWidget(avatar)
        header_layout.addWidget(self.user_label)
        header_layout.addWidget(self.logout_button)

    # --------------------------------------------------
    # SIDEBAR
    # --------------------------------------------------

    def create_sidebar(self):

        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(250)

        self.sidebar_layout = QVBoxLayout(self.sidebar)
        self.sidebar_layout.setContentsMargins(18, 22, 18, 22)
        self.sidebar_layout.setSpacing(9)

        sidebar_header = QHBoxLayout()
        sidebar_header.setContentsMargins(0, 0, 0, 0)
        sidebar_header.setSpacing(0)
        sidebar_header.addStretch(1)

        self.sidebar_toggle_button = QPushButton()
        self.sidebar_toggle_button.setObjectName("sidebarToggle")
        self.sidebar_toggle_button.setFixedSize(40, 40)
        self.sidebar_toggle_button.setIcon(
            QIcon(str(ASSETS_DIR / "icons" / "navigation" / "menu.svg"))
        )
        self.sidebar_toggle_button.setIconSize(QSize(20, 20))
        self.sidebar_toggle_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.sidebar_toggle_button.setToolTip("Collapse navigation")
        self.sidebar_toggle_button.setAccessibleName("Navigation menu")
        self.sidebar_toggle_button.setAccessibleDescription(
            "Collapse or expand the sidebar navigation"
        )
        self.sidebar_toggle_button.clicked.connect(self.toggle_sidebar)
        sidebar_header.addWidget(self.sidebar_toggle_button)
        self.sidebar_layout.addLayout(sidebar_header)

        self.logo = QLabel("NUTRITION")
        self.logo.setObjectName("logo")

        self.logo_subtitle = QLabel("EXPERT SYSTEM")
        self.logo_subtitle.setObjectName("logoSubtitle")

        self.sidebar_layout.addWidget(self.logo)
        self.sidebar_layout.addWidget(self.logo_subtitle)
        self.logo.hide()
        self.logo_subtitle.hide()
        self.navigation_label = QLabel("WORKSPACE")
        self.navigation_label.setObjectName("sectionLabel")
        self.sidebar_layout.addWidget(self.navigation_label)
        self.navigation_label.hide()

        navigation_items = [
            ("Dashboard", "dashboard", "dashboard"),
            ("Daily Meal Log", "meal_log", "meals"),
            ("Meal Tracking", "meals", "meals"),
            ("Meal Planner", "planner", "reports"),
            ("Recommendations", "recommendations", "recommendations"),
            ("Food Database", "foods", "foods"),
            ("Nutrition Insights", "insights", "reports"),
            ("Reports & Analytics", "reports", "reports"),
            ("My Profile", "profiles", "profile"),
        ]

        for label, page_id, icon_name in navigation_items:

            button = QPushButton(label)
            button.setObjectName("navButton")
            button.setIcon(self.get_navigation_icon(icon_name, False))
            button.setIconSize(QSize(18, 18))
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(44)

            button.clicked.connect(
                lambda checked=False, pid=page_id:
                self.switch_page(pid)
            )

            self.navigation_buttons[page_id] = button
            self.navigation_icons[page_id] = icon_name
            self.sidebar_layout.addWidget(button)

        self.sidebar_layout.addStretch()

        self.version_label = QLabel("NUTRITION EXPERT SYSTEM  •  V1.0")
        self.version_label.setObjectName("versionLabel")
        self.sidebar_layout.addWidget(self.version_label)

    def update_sidebar_mode(self):

        if self.sidebar_mode == "expanded":

            self.sidebar.show()
            self.sidebar.setFixedWidth(250)
            self.sidebar_layout.setContentsMargins(18, 22, 18, 22)

            self.sidebar_toggle_button.setToolTip("Collapse navigation")
            self.sidebar_toggle_button.setAccessibleName("Navigation menu")

            self.logo.hide()
            self.logo_subtitle.hide()
            self.navigation_label.hide()
            self.version_label.show()
            self.version_label.setText(
                "NUTRITION EXPERT SYSTEM  •  V1.0"
            )
            self.version_label.setAlignment(Qt.AlignmentFlag.AlignLeft)

            for page_id, button in self.navigation_buttons.items():
                button.setText(
                    self.get_navigation_label(page_id)
                )
                button.setIconSize(QSize(18, 18))
                button.setAccessibleName(self.get_navigation_label(page_id))
                button.setStyleSheet("")
                button.setToolTip(self.get_navigation_label(page_id))

        elif self.sidebar_mode == "collapsed":

            self.sidebar.show()
            self.sidebar.setFixedWidth(78)
            self.sidebar_layout.setContentsMargins(10, 22, 10, 22)

            self.sidebar_toggle_button.setToolTip("Expand navigation")
            self.sidebar_toggle_button.setAccessibleName("Navigation menu")

            self.logo.hide()
            self.logo_subtitle.hide()
            self.navigation_label.hide()
            self.version_label.setText("V1.0")
            self.version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.version_label.show()

            for page_id, button in self.navigation_buttons.items():
                button.setText("")
                button.setIconSize(QSize(22, 22))
                button.setToolTip(self.get_navigation_label(page_id))
                button.setAccessibleName(self.get_navigation_label(page_id))
                button.setStyleSheet(
                    "text-align: center; padding: 10px 4px;"
                )
        self.main_layout.activate()

    def get_sidebar_toggle_text(self):
        return ""

    def get_sidebar_toggle_tooltip(self):

        return (
            "Collapse navigation"
            if self.sidebar_mode == "expanded"
            else "Expand navigation"
        )

    @staticmethod
    def get_navigation_label(page_id):

        labels = {
            "dashboard": "Dashboard",
            "planner": "Meal Planner",
            "meal_log": "Daily Meal Log",
            "insights": "Nutrition Insights",
            "profiles": "My Profile",
            "foods": "Food Database",
            "meals": "Meal Tracking",
            "recommendations": "Recommendations",
            "reports": "Reports & Analytics",
        }
        return labels.get(page_id, page_id)

    def toggle_sidebar(self):
        self.sidebar_mode = (
            "collapsed" if self.sidebar_mode == "expanded" else "expanded"
        )

        self.update_sidebar_mode()

    # --------------------------------------------------
    # CONTENT AREA
    # --------------------------------------------------

    def create_content_area(self):

        self.content_container = QWidget()
        self.content_container.setObjectName("contentContainer")

        content_layout = QVBoxLayout(self.content_container)
        content_layout.setContentsMargins(28, 20, 28, 24)
        content_layout.setSpacing(18)

        self.page_title = QLabel("Dashboard")
        self.page_title.setObjectName("pageTitle")

        self.page_subtitle = QLabel(
            "Your personalized nutrition management workspace."
        )
        self.page_subtitle.setObjectName("pageSubtitle")
        self.page_subtitle.setWordWrap(True)

        content_layout.addWidget(self.page_title)
        content_layout.addWidget(self.page_subtitle)

        self.pages = QStackedWidget()
        self.pages.setObjectName("pageStack")

        self.create_pages()
        content_layout.addWidget(self.pages, 1)

        self.switch_page("dashboard")

    # --------------------------------------------------
    # SCROLLABLE PAGE
    # --------------------------------------------------

    @staticmethod
    def create_scrollable_page(page):

        scroll_area = QScrollArea()
        scroll_area.setObjectName("pageScrollArea")
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll_area.setWidget(page)

        return scroll_area

    # --------------------------------------------------
    # APPLICATION PAGES
    # --------------------------------------------------

    def create_pages(self):
        self._page_factories = {
            "dashboard": self._build_dashboard_page,
            "insights": self._build_insights_page,
            "profiles": self._build_profile_page,
            "foods": self._build_food_database_page,
            "meals": self._build_meal_tracking_page,
            "meal_log": self._build_daily_meal_log_page,
            "planner": self._build_meal_planner_page,
            "recommendations": self._build_recommendations_page,
            "reports": self._build_reports_page,
        }

        # Keep every navigation destination and its stable stack index, while
        # delaying page construction until its first visit.
        for page_id in self._page_factories:
            placeholder = QWidget()
            placeholder.setObjectName(f"{page_id}PagePlaceholder")
            self.page_indices[page_id] = self.pages.addWidget(placeholder)
            self._page_widgets[page_id] = placeholder

        self._ensure_page_initialized("dashboard")

    def _build_dashboard_page(self):
        from src.nutrition_expert.ui.dashboard_page import DashboardPage

        page = DashboardPage(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )
        page.insights_requested.connect(lambda: self.switch_page("insights"))
        page.setStyleSheet("")
        return page, False

    def _build_insights_page(self):
        from src.nutrition_expert.ui.nutrition_insights_page import (
            NutritionInsightsPage,
        )

        return NutritionInsightsPage(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        ), True

    def _build_profile_page(self):
        from src.nutrition_expert.ui.profile_page import MyProfilePage

        page = MyProfilePage(
            session_manager=self.session_manager,
            database_manager=self.database_manager,
            authentication_service=self.authentication_service,
        )
        page.account_deleted.connect(self.handle_logout)
        page.setStyleSheet("")
        return page, True

    def _build_food_database_page(self):
        from src.nutrition_expert.ui.food_database_page import FoodDatabasePage

        page = FoodDatabasePage(database_manager=self.database_manager)
        page.setStyleSheet("")
        return page, True

    def _build_meal_tracking_page(self):
        from src.nutrition_expert.ui.phase2_pages import MealTrackingPage

        page = MealTrackingPage(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )
        page.log_requested.connect(self.open_daily_meal_log)
        page.setStyleSheet("")
        return page, True

    def _build_daily_meal_log_page(self):
        from src.nutrition_expert.ui.phase2_pages import DailyMealLogPage

        return DailyMealLogPage(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        ), True

    def _build_meal_planner_page(self):
        from src.nutrition_expert.ui.phase2_pages import MealPlannerPage

        return MealPlannerPage(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        ), True

    def _build_recommendations_page(self):
        from src.nutrition_expert.ui.recommendations_page import (
            RecommendationsPage,
        )

        page = RecommendationsPage(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )
        page.setStyleSheet("")
        return page, True

    def _build_reports_page(self):
        from src.nutrition_expert.ui.reports_page import ReportsPage

        page = ReportsPage(
            database_manager=self.database_manager,
            session_manager=self.session_manager,
        )
        page.setStyleSheet("")
        return page, False

    def _ensure_page_initialized(self, page_id):
        if page_id in self._page_initialized:
            return self._page_widgets[page_id]

        factory = self._page_factories.get(page_id)
        if factory is None:
            return None

        page, scrollable = factory()
        page_widget = self.create_scrollable_page(page) if scrollable else page
        index = self.page_indices[page_id]
        placeholder = self._page_widgets[page_id]
        self.pages.removeWidget(placeholder)
        self.pages.insertWidget(index, page_widget)
        placeholder.deleteLater()

        self._page_widgets[page_id] = page_widget
        self._page_initialized.add(page_id)
        setattr(self, self._PAGE_ATTRIBUTE_FOR_ID[page_id], page)
        return page_widget

    # --------------------------------------------------
    # NAVIGATION
    # --------------------------------------------------

    def switch_page(self, page_id):

        if page_id not in self.page_indices:
            return

        self._ensure_page_initialized(page_id)
        self.pages.setCurrentIndex(self.page_indices[page_id])

        titles = {
            "dashboard": "Dashboard",
            "planner": "Meal Planner",
            "meal_log": "Daily Meal Log",
            "insights": "Nutrition Insights",
            "profiles": "My Profile",
            "foods": "Food Database",
            "meals": "Meal Tracking",
            "recommendations": "Recommendations",
            "reports": "Reports & Analytics",
        }

        subtitles = {
            "dashboard": (
                "Your personalized nutrition management workspace."
            ),
            "planner": "Build safe daily and weekly meal plans from your nutrition profile.",
            "meal_log": "Record the foods you actually eat each day.",
            "insights": "Explore your meals, food groups, and daily nutrition details.",
            "profiles": (
                "View and manage your personal nutrition information."
            ),
            "foods": (
                "Explore food items and their nutritional information."
            ),
            "meals": (
                "Track daily food intake and meals."
            ),
            "recommendations": (
                "Explore personalized dietary recommendations."
            ),
            "reports": (
                "Review nutrition summaries and progress."
            ),
        }

        self.page_title.setText(titles[page_id])
        self.page_subtitle.setText(subtitles[page_id])
        self.page_title.setVisible(page_id != "dashboard")
        self.page_subtitle.setVisible(page_id != "dashboard")

        for key, button in self.navigation_buttons.items():
            active = key == page_id
            button.setProperty("active", active)
            button.setChecked(active)
            button.setIcon(
                self.get_navigation_icon(
                    self.navigation_icons[key],
                    active,
                )
            )
            button.style().unpolish(button)
            button.style().polish(button)

    def open_daily_meal_log(self):
        """Open the actual-consumption editor on the tracked date."""
        from PySide6.QtCore import QDate

        selected = self.meal_tracking_page._get_selected_date()
        self.daily_meal_log_page.date.setDate(
            QDate.fromString(selected, "yyyy-MM-dd")
        )
        self.switch_page("meal_log")

    @staticmethod
    def get_navigation_icon(icon_name, active=False):
        state = "active" if active else "default"
        path = (
            ASSETS_DIR
            / "icons"
            / "navigation"
            / f"{icon_name}-{state}.svg"
        )
        return QIcon(str(path))

    # --------------------------------------------------
    # LOGOUT
    # --------------------------------------------------

    def handle_logout(self):
        """Ask the application controller to end this window's session."""

        self.logout_requested.emit()

    # --------------------------------------------------
    # SHARED APPLICATION THEME
    # --------------------------------------------------

    def apply_styles(self):

        apply_theme(self)
