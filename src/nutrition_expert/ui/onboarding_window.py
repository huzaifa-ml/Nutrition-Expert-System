"""First-launch welcome tour and existing account-choice entry point."""

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QSettings, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.nutrition_expert.ui.components import PhotoBackdrop, PhotoBanner
from src.nutrition_expert.ui.theme import ASSETS_DIR, apply_theme


class OnboardingWindow(QMainWindow):
    """Three-page introduction that hands off to the existing login form."""

    login_requested = Signal()
    create_account_requested = Signal()

    SETTINGS_ORGANIZATION = "NutritionExpertSystem"
    SETTINGS_APPLICATION = "NutritionExpertSystem"
    COMPLETED_KEY = "onboarding/completed"
    INTRO_COMPLETED_KEY = "onboarding/introduction_completed"

    INTRO_PAGES = (
        {
            "title": "Welcome to\nNutrition Expert System",
            "description": (
                "Your personal nutrition companion\n"
                "for a healthier life."
            ),
            "image": ASSETS_DIR / "images" / "onboarding" / "onboarding_welcome.jpg",
            "overlay": "welcome",
            "capabilities": (),
        },
        {
            "title": "Your Personal Nutrition\nExpert",
            "description": (
                "Get personalized nutrition assessments and practical food "
                "recommendations based on your profile, goals, and dietary preferences."
            ),
            "image": ASSETS_DIR / "images" / "onboarding" / "onboarding_about.jpg",
            "overlay": "right",
            "capabilities": (
                (
                    "Personalized Nutrition Assessment",
                    "Uses your profile to estimate the nutrition you need.",
                ),
                (
                    "Smart Food Recommendations",
                    "Explore foods suited to your goals and dietary constraints.",
                ),
                (
                    "Dietary Guidance",
                    "Accounts for saved dietary preferences and allergies.",
                ),
            ),
        },
        {
            "title": "Your Health Journey,\nSimplified",
            "description": (
                "Track your meals, monitor your daily nutrition, and understand "
                "your progress with clear reports and insights."
            ),
            "image": ASSETS_DIR / "images" / "onboarding" / "onboarding_tracking.jpg",
            "overlay": "tracking",
            "capabilities": (
                (
                    "Meal Tracking",
                    "Record meals and review the foods you have logged.",
                ),
                (
                    "Daily Nutrition Monitoring",
                    "See daily calories and nutrients from available food data.",
                ),
                (
                    "Reports & Analytics",
                    "Review supported summaries, trends, and nutrition reports.",
                ),
            ),
        },
    )

    def __init__(self, start_at_choice=False, persist_progress=True):
        super().__init__()
        self.persist_progress = persist_progress

        self.settings = QSettings(
            self.SETTINGS_ORGANIZATION,
            self.SETTINGS_APPLICATION,
        )

        self.setWindowTitle("Nutrition Expert System")
        self.setMinimumSize(900, 650)
        self.resize(1050, 760)

        self.next_buttons = []
        self.skip_buttons = []
        self.dot_buttons = []
        self._transition_animation = None

        self.pages = QStackedWidget()
        self.pages.setObjectName("onboardingPages")
        self.intro_pages = []

        for index, specification in enumerate(self.INTRO_PAGES):
            page = self.create_intro_page(index, specification)
            self.intro_pages.append(page)
            self.pages.addWidget(page)

        self.choice_page = self.create_choice_page()
        self.pages.addWidget(self.choice_page)
        self.setCentralWidget(self.pages)

        self.pages.setCurrentIndex(3 if start_at_choice else 0)
        self.apply_styles()
        self.update_navigation()

    def create_intro_page(self, page_index, specification):
        page = PhotoBackdrop(
            specification["image"],
            overlay=specification["overlay"],
        )
        page.setObjectName(f"tourPage{page_index + 1}")

        layout = QVBoxLayout(page)
        layout.setContentsMargins(64, 0 if page_index == 2 else 38, 64, 25)
        layout.setSpacing(0)

        title = QLabel(specification["title"])
        title.setObjectName("tourTitle")
        title.setProperty("hero", page_index == 0)
        title.setWordWrap(True)
        description = QLabel(specification["description"])
        description.setObjectName("tourDescription")
        description.setWordWrap(True)
        capabilities = specification["capabilities"]

        if page_index == 0:
            layout.addSpacing(18)
            title.setProperty("tourPage", 1)
            title.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            title.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Preferred,
            )
            title.setMaximumWidth(1250)
            layout.addWidget(title)
            layout.addSpacing(19)
            description.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            description.setMinimumWidth(600)
            description.setMaximumWidth(1050)
            layout.addWidget(description, 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addStretch(1)
        else:
            title.setProperty("tourPage", page_index + 1)
            title.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
            title.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Preferred,
            )
            title.setMaximumWidth(1200)
            description.setProperty("tourPage", page_index + 1)
            description.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            description.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Preferred,
            )
            description.setMinimumWidth(640)
            description.setMinimumHeight(60)
            description.setMaximumWidth(820)
            layout.addSpacing(15)
            layout.addWidget(title, 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addSpacing(12)
            layout.addWidget(description, 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addStretch(2)

            feature_row = QWidget()
            feature_row.setObjectName("tourFeatureRow")
            feature_row.setProperty("tourPage", page_index + 1)
            feature_row.setFixedHeight(120)
            feature_row.setMinimumWidth(760)
            feature_row.setMaximumWidth(820)
            feature_layout = QHBoxLayout(feature_row)
            feature_layout.setContentsMargins(12, 2, 12, 2)
            feature_layout.setSpacing(8)
            for index, (heading, body) in enumerate(capabilities, start=1):
                if index > 1:
                    divider = QFrame()
                    divider.setObjectName("tourFeatureDivider")
                    divider.setFrameShape(QFrame.Shape.VLine)
                    divider.setFixedWidth(1)
                    feature_layout.addWidget(divider)
                feature_layout.addWidget(
                    self.create_capability_item(
                        index,
                        heading,
                        body,
                        page_index + 1,
                    ),
                    1,
                )
        footer = self.create_tour_footer(page_index)
        if page_index == 0:
            layout.addWidget(footer)
        else:
            bottom_area = QWidget(page)
            bottom_area.setObjectName("tourBottomArea")
            bottom_area.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            bottom_area.setFixedHeight(197 if page_index == 1 else 209)
            bottom_layout = QGridLayout(bottom_area)
            bottom_layout.setContentsMargins(0, 0, 0, 0)
            bottom_layout.setSpacing(0)
            bottom_layout.addWidget(
                footer,
                0,
                0,
                alignment=Qt.AlignmentFlag.AlignBottom,
            )
            bottom_layout.addWidget(
                feature_row,
                0,
                0,
                alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            )
            layout.addStretch(1)
            layout.addWidget(bottom_area)
        return page

    @staticmethod
    def create_capability_item(index, heading, body, page_number=None):
        item = QWidget()
        item.setObjectName("tourFeatureItem")
        item_layout = QVBoxLayout(item)
        item_layout.setContentsMargins(8, 1, 8, 1)
        item_layout.setSpacing(3)

        number = QLabel(f"0{index}")
        number.setObjectName("tourFeatureNumber")
        number.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        number.setFixedSize(26, 26)

        title = QLabel(heading)
        title.setObjectName("tourFeatureTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        title.setWordWrap(True)
        if page_number == 2:
            shadow = QGraphicsDropShadowEffect(title)
            shadow.setBlurRadius(4)
            shadow.setColor(QColor(0, 0, 0, 230))
            shadow.setOffset(0, 1)
            title.setGraphicsEffect(shadow)

        description = QLabel(body)
        description.setObjectName("tourFeatureDescription")
        description.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        description.setWordWrap(True)
        description.setMaximumWidth(260)

        item_layout.addWidget(number, 0, Qt.AlignmentFlag.AlignHCenter)
        item_layout.addWidget(title)
        item_layout.addWidget(description, 1)
        return item

    def create_tour_footer(self, page_index):
        footer = QWidget()
        footer.setObjectName("tourFooter")
        footer.setFixedHeight(151 if page_index == 0 else 105)

        grid = QGridLayout(footer)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(0)
        grid.setVerticalSpacing(0)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 0)
        grid.setColumnStretch(2, 1)

        dots = QHBoxLayout()
        dots.setContentsMargins(0, 0, 0, 3)
        dots.setSpacing(12)
        page_dots = []
        for dot_index in range(3):
            dot = QToolButton()
            dot.setObjectName("tourDot")
            dot.setCheckable(True)
            dot.setCursor(Qt.CursorShape.PointingHandCursor)
            dot.setToolTip(f"Page {dot_index + 1}")
            dot.setAccessibleName(f"Go to introduction page {dot_index + 1}")
            dot.clicked.connect(
                lambda _checked=False, target=dot_index: self._go_to_intro_page(target)
            )
            page_dots.append(dot)
            dots.addWidget(dot)
        self.dot_buttons.append(page_dots)
        grid.addLayout(
            dots,
            0,
            1,
            alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
        )

        actions = QVBoxLayout()
        actions.setContentsMargins(0, 0, 0, 6 if page_index else 0)
        actions.setSpacing(8)

        next_button = QPushButton("Next  →")
        next_button.setObjectName("tourNextButton")
        next_button.setProperty("tourCompact", page_index > 0)
        next_button.setAccessibleName(
            "Finish introduction" if page_index == 2 else "Next introduction page"
        )
        next_button.setDefault(True)
        next_button.clicked.connect(self.next_page)

        skip_button = QPushButton("Get Started")
        skip_button.setObjectName("tourSkipButton")
        skip_button.setProperty("tourCompact", page_index > 0)
        skip_button.setAccessibleName("Skip introduction and get started")
        skip_button.clicked.connect(self.skip_intro)

        self.next_buttons.append(next_button)
        self.skip_buttons.append(skip_button)
        actions.addWidget(next_button)
        actions.addWidget(skip_button)
        action_alignment = Qt.AlignmentFlag.AlignRight | (
            Qt.AlignmentFlag.AlignTop
            if page_index == 0
            else Qt.AlignmentFlag.AlignBottom
        )
        grid.addLayout(actions, 0, 2, alignment=action_alignment)

        return footer

    def create_choice_page(self):
        """Keep the existing post-tour login and registration choice intact."""

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(20)

        photo = PhotoBanner(
            ASSETS_DIR / "images" / "onboarding" / "healthy-salad.jpg"
        )

        title = QLabel("Let's Get Started")
        title.setObjectName("headingLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        description = QLabel(
            "Choose an option to continue to your "
            "Nutrition Expert System."
        )
        description.setObjectName("descriptionLabel")
        description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        description.setWordWrap(True)

        login_button = QPushButton("Login to Your Account")
        login_button.setObjectName("primaryButton")
        login_button.clicked.connect(self.open_login)

        register_button = QPushButton("Create a New Account")
        register_button.setObjectName("secondaryButton")
        register_button.clicked.connect(self.open_registration)

        layout.addStretch()
        layout.addWidget(photo)
        layout.addWidget(title)
        layout.addWidget(description)
        layout.addSpacing(20)
        layout.addWidget(login_button)
        layout.addWidget(register_button)
        layout.addStretch()

        return page

    def _go_to_intro_page(self, page_index):
        if 0 <= page_index < len(self.intro_pages):
            self._set_page(page_index)

    def _set_page(self, page_index, animate=True):
        if page_index == self.pages.currentIndex():
            self.update_navigation()
            return

        page = self.pages.widget(page_index)
        if animate:
            effect = page.graphicsEffect()
            if not isinstance(effect, QGraphicsOpacityEffect):
                effect = QGraphicsOpacityEffect(page)
                page.setGraphicsEffect(effect)
            effect.setOpacity(0.0)

        self.pages.setCurrentIndex(page_index)
        self.update_navigation()

        if animate:
            if self._transition_animation is not None:
                self._transition_animation.stop()
            self._transition_animation = QPropertyAnimation(
                effect,
                b"opacity",
                self,
            )
            self._transition_animation.setDuration(180)
            self._transition_animation.setStartValue(0.0)
            self._transition_animation.setEndValue(1.0)
            self._transition_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._transition_animation.finished.connect(
                lambda target=page, opacity=effect: self._clear_page_effect(
                    target,
                    opacity,
                )
            )
            self._transition_animation.start()

    @staticmethod
    def _clear_page_effect(page, effect):
        if page.graphicsEffect() is effect:
            page.setGraphicsEffect(None)
            page.update()
            for child in page.findChildren(QWidget):
                child.update()

    def next_page(self):
        current = self.pages.currentIndex()
        if current < 2:
            self._set_page(current + 1)
        elif current == 2:
            self.finish_intro()

    def previous_page(self):
        current = self.pages.currentIndex()
        if 0 < current < 3:
            self._set_page(current - 1)

    def skip_intro(self):
        self.finish_intro()

    def finish_intro(self):
        """Persist the introduction, then open the existing login form."""

        if self.persist_progress:
            self.settings.setValue(self.INTRO_COMPLETED_KEY, True)
            self.settings.sync()
        self.login_requested.emit()
        self.close()

    def update_navigation(self):
        current = self.pages.currentIndex()
        if not 0 <= current < len(self.intro_pages):
            return

        for page_index, dots in enumerate(self.dot_buttons):
            for dot_index, dot in enumerate(dots):
                active = dot_index == current
                dot.setChecked(active)
                dot.setProperty("active", active)
                dot.setFixedSize(28 if active else 12, 12)
                dot.style().unpolish(dot)
                dot.style().polish(dot)

        for page_index, button in enumerate(self.next_buttons):
            button.setText("Finish  →" if page_index == 2 else "Next  →")

    def complete_onboarding(self):
        """Mark both the introduction and the existing account-choice step done."""

        if not self.persist_progress:
            return
        self.settings.setValue(self.INTRO_COMPLETED_KEY, True)
        self.settings.setValue(self.COMPLETED_KEY, True)
        self.settings.sync()

    def open_login(self):
        self.complete_onboarding()
        self.login_requested.emit()
        self.close()

    def open_registration(self):
        self.complete_onboarding()
        self.create_account_requested.emit()
        self.close()

    def apply_styles(self):
        apply_theme(self)
