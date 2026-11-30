
from PySide6.QtCore import QSize, Qt, Signal, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QScrollArea,
    QButtonGroup,
    QToolButton,
)

from src.nutrition_expert.services.authentication_service import (
    AuthenticationService,
)
from src.nutrition_expert.core.session_manager import SessionManager
from src.nutrition_expert.ui.theme import ASSETS_DIR
from src.nutrition_expert.ui.notifications import NotificationDialog


from src.nutrition_expert.ui.theme import apply_theme


class AuthRightPanel(QFrame):
    """Dark authentication surface with restrained native leaf outlines."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_leaf_cluster(
            painter,
            self.width() - 44,
            54,
            -138,
            1.35,
        )
        self._draw_leaf_cluster(
            painter,
            self.width() - 42,
            self.height() - 52,
            145,
            1.45,
        )
        painter.end()

    @staticmethod
    def _draw_leaf_cluster(painter, x, y, angle, scale):
        painter.save()
        painter.translate(x, y)
        painter.rotate(angle)
        painter.scale(scale, scale)
        outline = QPen(QColor(190, 147, 72, 46), 1.25)
        vein = QPen(QColor(190, 147, 72, 34), 1.0)
        painter.setPen(outline)
        painter.setBrush(QColor(190, 147, 72, 7))
        painter.drawLine(0, 0, 54, 0)

        for origin_x, origin_y, leaf_angle in (
            (8, 0, -50),
            (21, 0, 48),
            (34, 0, -48),
            (45, 0, 38),
        ):
            painter.save()
            painter.translate(origin_x, origin_y)
            painter.rotate(leaf_angle)
            leaf = QPainterPath()
            leaf.moveTo(0, 0)
            leaf.cubicTo(10, -15, 29, -19, 38, -10)
            leaf.cubicTo(30, 3, 12, 8, 0, 0)
            painter.drawPath(leaf)
            painter.setPen(vein)
            painter.drawLine(0, 0, 36, -9)
            painter.restore()

        painter.restore()


class AuthBrandPanel(QFrame):
    """Brand surface with the quiet gold botanical curves from the reference."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = self.rect()

        # Broad, translucent arcs keep the left panel dimensional without
        # competing with the brand copy.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(181, 128, 43, 10))
        painter.drawEllipse(-bounds.width() * 0.60, -bounds.height() * 0.30,
                            bounds.width() * 1.50, bounds.height() * 0.90)
        painter.setBrush(QColor(181, 128, 43, 7))
        painter.drawEllipse(-bounds.width() * 0.42, bounds.height() * 0.69,
                            bounds.width() * 1.60, bounds.height() * 0.82)

        gold = QPen(QColor(205, 151, 55, 125), 1.2)
        painter.setPen(gold)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        top_curve = QPainterPath()
        top_curve.moveTo(0, bounds.height() * 0.20)
        top_curve.cubicTo(bounds.width() * 0.28, bounds.height() * 0.14,
                          bounds.width() * 0.28, bounds.height() * 0.04,
                          bounds.width() * 0.55, 0)
        painter.drawPath(top_curve)

        bottom_curve = QPainterPath()
        bottom_curve.moveTo(0, bounds.height() * 0.82)
        bottom_curve.cubicTo(bounds.width() * 0.25, bounds.height() * 0.85,
                             bounds.width() * 0.65, bounds.height() * 1.04,
                             bounds.width(), bounds.height() * 0.98)
        painter.drawPath(bottom_curve)
        painter.end()


class AuthWindow(QMainWindow):
    """Authentication interface for the Nutrition Expert System."""

    authenticated = Signal(dict)

    def __init__(
        self,
        authentication_service=None,
        session_manager=None,
        initial_page="login",
    ):
        super().__init__()

        self.session_manager = session_manager or SessionManager()

        self.auth_service = (
            authentication_service
            or AuthenticationService(
                session_manager=self.session_manager
            )
        )

        self.recovery_questions = []
        self.recovery_token = None
        self.recovery_verified_username = None

        self.registration_step = 0

        self.setWindowTitle("Nutrition Expert System - Login")
        self.setMinimumSize(1040, 680)
        self.resize(1360, 860)

        self.setup_ui()

        self.apply_styles()

        if initial_page == "registration":
            self.open_registration_page()

    # --------------------------------------------------
    # MAIN INTERFACE
    # --------------------------------------------------

    def setup_ui(self):

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)

        shell = QFrame()
        shell.setObjectName("authShell")
        shell_layout = QHBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        visual_panel = AuthBrandPanel()
        visual_panel.setObjectName("authVisualPanel")
        visual_layout = QVBoxLayout(visual_panel)
        visual_layout.setContentsMargins(28, 40, 28, 40)
        visual_layout.setSpacing(20)

        brand_copy = QFrame()
        brand_copy.setObjectName("authBrandCopy")
        brand_copy_layout = QVBoxLayout(brand_copy)
        brand_copy_layout.setContentsMargins(12, 8, 12, 8)
        brand_copy_layout.setSpacing(0)

        brand_mark = QSvgWidget(str(ASSETS_DIR / "images" / "branding" / "nutrition-apple.svg"))
        brand_mark.setObjectName("authBrandMark")
        brand_mark.setFixedSize(72, 72)

        brand = QLabel("Nutrition Expert System")
        brand.setObjectName("authBrandTitle")
        brand.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        brand.setWordWrap(False)

        tagline_row = QWidget()
        tagline_row.setObjectName("authTaglineRow")
        tagline_layout = QHBoxLayout(tagline_row)
        tagline_layout.setContentsMargins(0, 0, 0, 0)
        tagline_layout.setSpacing(12)
        tagline_rule_left = QFrame()
        tagline_rule_left.setObjectName("authTaglineRule")
        tagline_rule_left.setFixedWidth(42)
        tagline_rule_right = QFrame()
        tagline_rule_right.setObjectName("authTaglineRule")
        tagline_rule_right.setFixedWidth(42)
        tagline = QLabel("Smarter Nutrition. Healthier You.")
        tagline.setObjectName("authBrandTagline")
        tagline.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        tagline.setWordWrap(False)
        tagline.setMinimumWidth(280)
        tagline_layout.addStretch(1)
        tagline_layout.addWidget(tagline_rule_left)
        tagline_layout.addWidget(tagline)
        tagline_layout.addWidget(tagline_rule_right)
        tagline_layout.addStretch(1)

        welcome = QLabel("Welcome Back")
        welcome.setObjectName("authWelcomeTitle")
        welcome.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        welcome.setWordWrap(True)
        welcome_detail = QLabel("Sign in to continue your nutrition journey.")
        welcome_detail.setObjectName("authWelcomeDetail")
        welcome_detail.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        welcome_detail.setWordWrap(True)

        brand_copy_layout.addWidget(brand_mark, 0, Qt.AlignmentFlag.AlignHCenter)
        brand_copy_layout.addSpacing(18)
        brand_copy_layout.addWidget(brand)
        brand_copy_layout.addSpacing(6)
        brand_copy_layout.addWidget(tagline_row)
        brand_copy_layout.addSpacing(34)
        brand_copy_layout.addWidget(welcome)
        brand_copy_layout.addSpacing(6)
        brand_copy_layout.addWidget(welcome_detail)
        visual_layout.addStretch(1)
        visual_layout.addWidget(brand_copy)
        visual_layout.addStretch(1)

        self.pages = QStackedWidget()
        self.pages.setObjectName("authPages")

        self.login_page = self.create_login_page()
        self.registration_page = self.create_registration_page()
        self.recovery_page = self.create_recovery_page()

        self.pages.addWidget(self.login_page)
        self.pages.addWidget(self.registration_page)
        self.pages.addWidget(self.recovery_page)

        auth_panel = AuthRightPanel()
        auth_panel.setObjectName("authRightRegion")
        self.auth_right_region = auth_panel
        auth_layout = QVBoxLayout(auth_panel)
        auth_layout.setContentsMargins(24, 24, 24, 24)
        auth_layout.setSpacing(0)
        auth_layout.addStretch(1)

        self.auth_card = QFrame()
        self.auth_card.setObjectName("authFloatingCard")
        self.auth_card.setMinimumWidth(0)
        self.auth_card.setMaximumWidth(680)
        card_layout = QVBoxLayout(self.auth_card)
        card_layout.setContentsMargins(30, 24, 30, 24)
        card_layout.setSpacing(12)

        card_shadow = QGraphicsDropShadowEffect(self.auth_card)
        card_shadow.setBlurRadius(18)
        card_shadow.setColor(QColor(0, 0, 0, 95))
        card_shadow.setOffset(0, 5)
        self.auth_card.setGraphicsEffect(card_shadow)

        tab_bar = QWidget()
        tab_bar.setObjectName("authTabBar")
        tab_layout = QHBoxLayout(tab_bar)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.setSpacing(0)

        self.login_tab = QPushButton("Login")
        self.login_tab.setObjectName("authTab")
        self.login_tab.setCheckable(True)
        self.register_tab = QPushButton("Register")
        self.register_tab.setObjectName("authTab")
        self.register_tab.setCheckable(True)
        self.auth_tab_group = QButtonGroup(self)
        self.auth_tab_group.setExclusive(True)
        self.auth_tab_group.addButton(self.login_tab, 0)
        self.auth_tab_group.addButton(self.register_tab, 1)
        self.login_tab.clicked.connect(lambda: self.set_auth_tab("login"))
        self.register_tab.clicked.connect(self.open_registration_page)
        tab_layout.addWidget(self.login_tab, 1)
        tab_layout.addWidget(self.register_tab, 1)

        card_layout.addWidget(tab_bar)
        card_layout.addWidget(self.pages, 1)

        auth_layout.addWidget(self.auth_card, 0, Qt.AlignmentFlag.AlignHCenter)
        auth_layout.addStretch(1)

        shell_layout.addWidget(visual_panel, 42)
        shell_layout.addWidget(auth_panel, 58)
        main_layout.addWidget(shell, 1)
        self.set_auth_tab("login")

    def set_auth_tab(self, page):
        """Switch between the existing login and registration forms."""

        if page == "register":
            self.open_registration_page()
            return
        self.login_tab.setChecked(True)
        self.register_tab.setChecked(False)
        self.pages.setCurrentWidget(self.login_page)
        self.setWindowTitle("Nutrition Expert System - Login")
        self.update_auth_card_size()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self.update_auth_card_size)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.update_auth_card_size)

    def update_auth_card_size(self):
        if not hasattr(self, "auth_card") or not hasattr(self, "auth_right_region"):
            return
        current_page = self.pages.currentWidget()
        if current_page is self.login_page:
            target_height = 560
        elif current_page is self.registration_page:
            target_height = (680, 580, 680)[self.registration_step]
        else:
            target_height = 620
        available_height = self.auth_right_region.height() - 48
        if available_height > 0:
            target_height = min(target_height, available_height)
        self.auth_card.setFixedHeight(target_height)
        available_width = self.auth_right_region.width() - 48
        if available_width > 0:
            self.auth_card.setFixedWidth(min(660, available_width))

    def create_page_container(self, title, subtitle):

        container = QFrame()
        container.setObjectName("authFormPage")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(18)

        if title != "Welcome Back":
            heading = QLabel(title)
            heading.setObjectName("authFormTitle")
            heading.setAlignment(Qt.AlignmentFlag.AlignLeft)

            description = QLabel(subtitle)
            description.setObjectName("authFormDescription")
            description.setAlignment(Qt.AlignmentFlag.AlignLeft)
            description.setWordWrap(True)

            layout.addWidget(heading)
            layout.addWidget(description)
            layout.addSpacing(4)

        return container, layout

    # --------------------------------------------------
    # LOGIN PAGE
    # --------------------------------------------------

    def create_login_page(self):

        container, layout = self.create_page_container(
            "Sign in to your account",
            "Enter your details to access your nutrition dashboard.",
        )

        self.login_username = QLineEdit()
        self.login_username.setObjectName("authInput")
        self.login_username.setPlaceholderText("Username or Profile ID")

        self.login_password = QLineEdit()
        self.login_password.setObjectName("authInput")
        self.login_password.setPlaceholderText("Password")
        self.login_password.setEchoMode(
            QLineEdit.EchoMode.Password
        )

        username_field = self.create_icon_field("user", self.login_username)
        password_field, self.login_password_toggle = self.create_password_field(
            "lock",
            self.login_password,
            "Show password",
        )
        layout.addWidget(username_field)
        layout.addWidget(password_field)

        forgot_button = QPushButton("Forgot password?")
        forgot_button.setObjectName("linkButton")
        forgot_button.clicked.connect(
            self.open_recovery_page
        )

        layout.addWidget(forgot_button, alignment=Qt.AlignmentFlag.AlignRight)

        login_button = QPushButton("Sign In")
        login_button.setObjectName("authPrimaryButton")
        login_button.clicked.connect(self.handle_login)

        layout.addWidget(login_button)

        account_prompt = QWidget()
        account_prompt.setObjectName("authAccountPrompt")
        account_prompt_layout = QHBoxLayout(account_prompt)
        account_prompt_layout.setContentsMargins(0, 10, 0, 0)
        account_prompt_layout.setSpacing(5)
        prompt_rule_left = QFrame()
        prompt_rule_left.setObjectName("authPromptRule")
        prompt_rule_right = QFrame()
        prompt_rule_right.setObjectName("authPromptRule")
        prompt_text = QLabel("New here?")
        prompt_text.setObjectName("authPromptText")
        create_account_button = QPushButton("Create an account")
        create_account_button.setObjectName("authInlineLink")
        create_account_button.clicked.connect(self.open_registration_page)
        account_prompt_layout.addWidget(prompt_rule_left, 1)
        account_prompt_layout.addStretch(1)
        account_prompt_layout.addWidget(prompt_text)
        account_prompt_layout.addWidget(create_account_button)
        account_prompt_layout.addStretch(1)
        account_prompt_layout.addWidget(prompt_rule_right, 1)
        layout.addWidget(account_prompt)
        layout.addStretch(1)

        self.login_username.returnPressed.connect(
            self.login_password.setFocus
        )
        self.login_password.returnPressed.connect(
            self.handle_login
        )

        return container

    @staticmethod
    def style_form_labels(form):
        """Apply the compact authentication label style to form captions."""

        for row in range(form.rowCount()):
            item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
            if item is not None and item.widget() is not None:
                item.widget().setObjectName("authFormLabel")

    @classmethod
    def _svg_icon(cls, kind):
        paths = {
            "user": '<circle cx="12" cy="8" r="3.5"/><path d="M4.5 21v-2.2a7.5 7.5 0 0 1 15 0V21"/>',
            "lock": '<rect x="4.5" y="10" width="15" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/><circle cx="12" cy="15" r="1"/>',
            "eye": '<path d="M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="2.5"/>',
            "eye_off": '<path d="m3 3 18 18M10.6 6.2A10 10 0 0 1 12 6c6.4 0 10 6 10 6a16 16 0 0 1-3 3.6M6.2 6.2C3.5 8 2 12 2 12s3.6 6 10 6c1.3 0 2.4-.3 3.4-.7"/>',
        }
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
            'viewBox="0 0 24 24"><g fill="none" stroke="#C9C5BF" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            f'{paths[kind]}</g></svg>'
        )
        renderer = QSvgRenderer(bytearray(svg, "utf-8"))
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        return QIcon(pixmap)

    @classmethod
    def create_icon_field(cls, kind, line_edit):
        field = QWidget()
        field.setObjectName("authField")
        row = QHBoxLayout(field)
        row.setContentsMargins(18, 4, 18, 4)
        row.setSpacing(16)
        icon = QLabel()
        icon.setObjectName("authFieldIcon")
        icon.setFixedSize(24, 24)
        icon.setPixmap(cls._svg_icon(kind).pixmap(24, 24))
        row.addWidget(icon)
        row.addWidget(line_edit, 1)
        return field

    @classmethod
    def create_password_field(cls, symbol, line_edit, accessible_name):
        field = cls.create_icon_field(symbol, line_edit)
        row = field.layout()
        toggle = QToolButton()
        toggle.setObjectName("authPasswordToggle")
        toggle.setCheckable(True)
        toggle.setIcon(cls._svg_icon("eye"))
        toggle.setIconSize(QSize(24, 24))
        toggle.setAccessibleName(accessible_name)
        toggle.setToolTip(accessible_name)
        toggle.toggled.connect(
            lambda visible: (
                line_edit.setEchoMode(
                    QLineEdit.EchoMode.Normal
                    if visible else QLineEdit.EchoMode.Password
                ),
                toggle.setIcon(
                    cls._svg_icon("eye_off" if visible else "eye")
                ),
                toggle.setAccessibleName(
                    "Hide password" if visible else "Show password"
                ),
            )
        )
        row.addWidget(toggle)
        return field, toggle

    def handle_login(self):

        username = self.login_username.text().strip()
        password = self.login_password.text()

        if not username or not password:
            self.show_error(
                "Please enter both username and password."
            )
            return

        try:
            profile = self.auth_service.authenticate(
                username,
                password,
            )

            if profile is None:
                self.show_error(
                    "Invalid username or password."
                )
                return

            self.session_manager.login(profile)

            self.authenticated.emit(profile)
            self.close()

        except Exception as error:
            self.show_error(str(error))

    # --------------------------------------------------
    # REGISTRATION NAVIGATION
    # --------------------------------------------------

    def open_registration_page(self):

        self.registration_step = 0
        self.registration_steps.setCurrentIndex(0)
        self.update_registration_navigation()
        self.update_auth_card_size()

        self.register_tab.setChecked(True)
        self.login_tab.setChecked(False)
        self.pages.setCurrentWidget(self.registration_page)
        self.setWindowTitle("Nutrition Expert System - Register")
        self.update_auth_card_size()

    def update_registration_navigation(self):

        step_titles = [
            "Step 1 of 3 — Personal Details",
            "Step 2 of 3 — Nutrition Profile",
            "Step 3 of 3 — Account Security",
        ]

        self.registration_progress.setText(
            step_titles[self.registration_step]
        )

        self.registration_previous_button.setEnabled(
            self.registration_step > 0
        )

        if self.registration_step == 2:
            self.registration_next_button.hide()
            self.registration_create_button.show()
        else:
            self.registration_next_button.show()
            self.registration_create_button.hide()

    def validate_registration_step(self):

        if self.registration_step == 0:

            if self.register_sex_group.checkedId() == -1:
                self.show_error(
                    "Please select your gender to continue."
                )
                return False

            if not self.register_name.text().strip():
                self.show_error("Please enter your full name.")
                self.register_name.setFocus()
                return False

            total_inches = (
                self.register_height_feet.value() * 12
                + self.register_height_inches.value()
            )
            height_cm = total_inches * 2.54
            if not 50 <= height_cm <= 250:
                self.show_error(
                    "Please enter a height between 50 cm and 250 cm."
                )
                return False

        elif self.registration_step == 2:

            username = self.register_username.text().strip()
            if not username:
                self.show_error(
                    "Please choose a username."
                )
                self.register_username.setFocus()
                return False

            if not 3 <= len(username) <= 30:
                self.show_error(
                    "Username must contain between 3 and 30 characters."
                )
                self.register_username.setFocus()
                return False

            if not all(
                character.isascii()
                and (character.isalnum() or character == "_")
                for character in username
            ):
                self.show_error(
                    "Username can contain only letters, numbers, and underscores."
                )
                self.register_username.setFocus()
                return False

            password = self.register_password.text()
            confirm_password = self.register_confirm_password.text()

            if len(password) < 8:
                self.show_error(
                    "Your password must contain at least 8 characters."
                )
                self.register_password.setFocus()
                return False

            if len(password) > 128:
                self.show_error(
                    "Your password cannot exceed 128 characters."
                )
                self.register_password.setFocus()
                return False

            if password != confirm_password:
                self.show_error(
                    "Passwords do not match."
                )
                self.register_confirm_password.setFocus()
                return False

            selected_questions = set()

            for question_combo, answer_input in zip(
                self.registration_question_combos,
                self.registration_answer_inputs,
            ):

                question_key = question_combo.currentData()

                if question_key in selected_questions:
                    self.show_error(
                        "Please select three different security questions."
                    )
                    return False

                selected_questions.add(question_key)

                if not answer_input.text().strip():
                    self.show_error(
                        "Please answer all three security questions."
                    )
                    answer_input.setFocus()
                    return False

        return True

    def next_registration_step(self):

        if not self.validate_registration_step():
            return

        if self.registration_step < 2:
            self.registration_step += 1

            self.registration_steps.setCurrentIndex(
                self.registration_step
            )

            self.update_registration_navigation()
            self.update_auth_card_size()

    def previous_registration_step(self):

        if self.registration_step > 0:
            self.registration_step -= 1

            self.registration_steps.setCurrentIndex(
                self.registration_step
            )

            self.update_registration_navigation()
            self.update_auth_card_size()

    # --------------------------------------------------
    # REGISTRATION PAGE
    # --------------------------------------------------

    def create_registration_page(self):

        container, layout = self.create_page_container(
            "Create Account",
            "Complete the following steps to build your nutrition profile.",
        )

        self.registration_progress = QLabel("Step 1 of 3 — Personal Details")
        self.registration_progress.setObjectName("sectionHeading")
        self.registration_progress.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(self.registration_progress)

        self.registration_steps = QStackedWidget()

        self.registration_steps.addWidget(
            self.create_personal_details_step()
        )

        self.registration_steps.addWidget(
            self.create_nutrition_profile_step()
        )

        self.registration_steps.addWidget(
            self.create_account_security_step()
        )

        layout.addWidget(self.registration_steps, 1)

        navigation_layout = QHBoxLayout()

        self.registration_previous_button = QPushButton(
            "Previous"
        )
        self.registration_previous_button.setObjectName(
            "secondaryButton"
        )
        self.registration_previous_button.clicked.connect(
            self.previous_registration_step
        )

        self.registration_next_button = QPushButton(
            "Next"
        )
        self.registration_next_button.setObjectName(
            "primaryButton"
        )
        self.registration_next_button.clicked.connect(
            self.next_registration_step
        )

        self.registration_create_button = QPushButton(
            "Create Account"
        )
        self.registration_create_button.setObjectName(
            "primaryButton"
        )
        self.registration_create_button.clicked.connect(
            self.handle_registration
        )

        navigation_layout.addWidget(
            self.registration_previous_button
        )
        navigation_layout.addStretch()
        navigation_layout.addWidget(
            self.registration_next_button
        )
        navigation_layout.addWidget(
            self.registration_create_button
        )

        layout.addLayout(navigation_layout)

        self.registration_create_button.hide()

        back_button = QPushButton("Back to Login")
        back_button.setObjectName("linkButton")
        back_button.clicked.connect(lambda: self.set_auth_tab("login"))

        layout.addWidget(back_button)

        self.update_registration_navigation()

        return container

    # --------------------------------------------------
    # REGISTRATION STEP 1 — PERSONAL DETAILS
    # --------------------------------------------------

    def create_personal_details_step(self):

        page = QWidget()
        outer_layout = QVBoxLayout(page)
        outer_layout.setContentsMargins(4, 4, 4, 4)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(10, 10, 10, 14)
        layout.setSpacing(12)

        heading = QLabel("Tell us about yourself")
        heading.setObjectName("sectionHeading")

        description = QLabel(
            "Add your personal details so we can estimate your nutrition needs."
        )
        description.setObjectName("subtitleLabel")
        description.setWordWrap(True)

        layout.addWidget(heading)
        layout.addWidget(description)

        gender_label = QLabel("Gender")
        gender_label.setObjectName("authFormLabel")
        layout.addWidget(gender_label)

        self.register_sex_group = QButtonGroup(self)
        self.register_sex_group.setExclusive(True)
        gender_layout = QHBoxLayout()
        gender_layout.setSpacing(12)

        self.register_male_button = QPushButton("Male")
        self.register_female_button = QPushButton("Female")
        for button in (self.register_male_button, self.register_female_button):
            button.setCheckable(True)
            button.setMinimumHeight(54)
            button.setObjectName("genderButton")
        self.register_sex_group.addButton(self.register_male_button, 0)
        self.register_sex_group.addButton(self.register_female_button, 1)
        gender_layout.addWidget(self.register_male_button)
        gender_layout.addWidget(self.register_female_button)
        layout.addLayout(gender_layout)

        form = QFormLayout()
        form.setSpacing(10)

        self.register_name = QLineEdit()
        self.register_name.setObjectName("authRegistrationInput")
        self.register_name.setPlaceholderText("Your full name")

        self.register_age = QSpinBox()
        self.register_age.setRange(18, 60)
        self.register_age.setValue(21)

        self.register_height_feet = QSpinBox()
        self.register_height_feet.setRange(1, 8)
        self.register_height_feet.setValue(5)
        self.register_height_feet.setSuffix(" ft")

        self.register_height_inches = QSpinBox()
        self.register_height_inches.setRange(0, 11)
        self.register_height_inches.setValue(7)
        self.register_height_inches.setSuffix(" in")

        height_widget = QWidget()
        height_layout = QHBoxLayout(height_widget)
        height_layout.setContentsMargins(0, 0, 0, 0)
        height_layout.setSpacing(10)

        height_layout.addWidget(self.register_height_feet)
        height_layout.addWidget(self.register_height_inches)
        height_layout.addStretch()

        self.register_weight = QDoubleSpinBox()
        self.register_weight.setRange(20, 300)
        self.register_weight.setDecimals(1)
        self.register_weight.setValue(65)
        self.register_weight.setSuffix(" kg")

        form.addRow("Full Name", self.register_name)
        form.addRow("Age", self.register_age)
        form.addRow("Height", height_widget)
        form.addRow("Weight", self.register_weight)
        self.style_form_labels(form)

        layout.addLayout(form)
        scroll.setWidget(content)
        outer_layout.addWidget(scroll)

        return page

    # --------------------------------------------------
    # REGISTRATION STEP 2 — NUTRITION PROFILE
    # --------------------------------------------------

    def create_nutrition_profile_step(self):

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 15, 10, 10)
        layout.setSpacing(15)

        heading = QLabel("Your Nutrition Profile")
        heading.setObjectName("sectionHeading")

        description = QLabel(
            "Choose your activity level and nutrition goal. "
            "You can update your preferences later."
        )
        description.setObjectName("subtitleLabel")
        description.setWordWrap(True)

        layout.addWidget(heading)
        layout.addWidget(description)

        form = QFormLayout()
        form.setSpacing(18)

        self.register_activity = QComboBox()
        self.register_activity.addItem(
            "Sedentary", "sedentary"
        )
        self.register_activity.addItem(
            "Lightly Active", "light"
        )
        self.register_activity.addItem(
            "Moderately Active", "moderate"
        )
        self.register_activity.addItem(
            "Very Active", "very_active"
        )
        self.register_activity.addItem(
            "Extra Active", "extra_active"
        )

        self.register_goal = QComboBox()
        self.register_goal.addItem(
            "Maintain Weight", "maintenance"
        )
        self.register_goal.addItem(
            "Healthy Weight Gain", "weight_gain"
        )
        self.register_goal.addItem(
            "Gradual Weight Loss", "weight_loss"
        )
        self.register_goal.addItem(
            "Sports Nutrition", "sports_nutrition"
        )

        form.addRow(
            "Activity Level",
            self.register_activity,
        )
        form.addRow(
            "Nutrition Goal",
            self.register_goal,
        )
        self.style_form_labels(form)

        layout.addLayout(form)
        layout.addStretch()

        return page

    # --------------------------------------------------
    # REGISTRATION STEP 3 — ACCOUNT SECURITY
    # --------------------------------------------------

    def create_account_security_step(self):

        page = QWidget()
        outer_layout = QVBoxLayout(page)
        outer_layout.setContentsMargins(5, 5, 5, 5)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(5, 5, 5, 5)
        content_layout.setSpacing(12)

        heading = QLabel("Secure Your Account")
        heading.setObjectName("sectionHeading")

        description = QLabel(
            "Choose a username and password, then set up "
            "three security questions for password recovery."
        )
        description.setObjectName("subtitleLabel")
        description.setWordWrap(True)

        content_layout.addWidget(heading)
        content_layout.addWidget(description)

        form = QFormLayout()
        form.setSpacing(12)

        self.register_username = QLineEdit()
        self.register_username.setObjectName("authRegistrationInput")
        self.register_username.setMaxLength(30)
        self.register_username.setPlaceholderText(
            "Choose a username"
        )

        self.register_password = QLineEdit()
        self.register_password.setObjectName("authInput")
        self.register_password.setMaxLength(128)
        self.register_password.setPlaceholderText(
            "At least 8 characters"
        )
        self.register_password.setEchoMode(
            QLineEdit.EchoMode.Password
        )

        self.register_confirm_password = QLineEdit()
        self.register_confirm_password.setObjectName("authInput")
        self.register_confirm_password.setMaxLength(128)
        self.register_confirm_password.setPlaceholderText(
            "Enter your password again"
        )
        self.register_confirm_password.setEchoMode(
            QLineEdit.EchoMode.Password
        )

        form.addRow("Username", self.register_username)
        password_field, self.register_password_toggle = self.create_password_field(
            "lock",
            self.register_password,
            "Show password",
        )
        confirm_field, self.register_confirm_password_toggle = self.create_password_field(
            "lock",
            self.register_confirm_password,
            "Show confirmation password",
        )
        form.addRow("Password", password_field)
        form.addRow(
            "Confirm Password",
            confirm_field,
        )
        self.style_form_labels(form)

        content_layout.addLayout(form)

        security_heading = QLabel(
            "Password Recovery Questions"
        )
        security_heading.setObjectName("sectionHeading")

        security_description = QLabel(
            "Select three different questions and provide answers. "
            "You will need at least two correct answers to recover "
            "your password."
        )
        security_description.setObjectName("subtitleLabel")
        security_description.setWordWrap(True)

        content_layout.addWidget(security_heading)
        content_layout.addWidget(security_description)

        self.registration_question_combos = []
        self.registration_answer_inputs = []

        question_options = list(
            self.auth_service.SECURITY_QUESTIONS.items()
        )

        for index in range(3):

            question_combo = QComboBox()

            for question_key, question_text in question_options:
                question_combo.addItem(
                    question_text,
                    question_key,
                )

            answer_input = QLineEdit()
            answer_input.setObjectName("authRegistrationInput")
            answer_input.setMaxLength(200)
            answer_input.setPlaceholderText(
                f"Answer to security question {index + 1}"
            )

            self.registration_question_combos.append(
                question_combo
            )
            self.registration_answer_inputs.append(
                answer_input
            )

            question_label = QLabel(f"Security Question {index + 1}")
            question_label.setObjectName("authFormLabel")
            content_layout.addWidget(question_label)
            content_layout.addWidget(question_combo)
            content_layout.addWidget(answer_input)

        scroll.setWidget(content)
        outer_layout.addWidget(scroll)

        return page

    # --------------------------------------------------
    # ACCOUNT CREATION
    # --------------------------------------------------

    def handle_registration(self):

        if not self.validate_registration_step():
            return

        password = self.register_password.text()
        confirm_password = self.register_confirm_password.text()

        if password != confirm_password:
            self.show_error("Passwords do not match.")
            return

        total_inches = (
            self.register_height_feet.value() * 12
            + self.register_height_inches.value()
        )

        height_cm = total_inches * 2.54

        if not 50 <= height_cm <= 250:
            self.show_error(
                "Please enter a height between 50 cm and 250 cm."
            )
            return

        security_answers = {}

        for question_combo, answer_input in zip(
            self.registration_question_combos,
            self.registration_answer_inputs,
        ):

            question_key = question_combo.currentData()
            answer = answer_input.text()

            if question_key in security_answers:
                self.show_error(
                    "Please select three different security questions."
                )
                return

            if not answer.strip():
                self.show_error(
                    "Please answer all three security questions."
                )
                return

            security_answers[question_key] = answer

        registered_username = self.register_username.text().strip()

        sex = (
            "male"
            if self.register_sex_group.checkedId() == 0
            else "female"
        )

        try:

            self.registration_create_button.setEnabled(False)

            self.auth_service.create_account(
                name=self.register_name.text().strip(),
                age=self.register_age.value(),
                sex=sex,
                height_cm=height_cm,
                weight_kg=self.register_weight.value(),
                activity_level=self.register_activity.currentData(),
                goal=self.register_goal.currentData(),
                password=password,
                username=registered_username,
                security_answers=security_answers,
            )

            NotificationDialog.success(
                self,
                "Account Created",
                "Your account has been created successfully.\n\n"
                "You can now sign in using your username and password.",
            )

            self.clear_registration_fields()

            self.login_username.setText(registered_username)
            self.login_password.clear()

            self.set_auth_tab("login")

        except (ValueError, TypeError) as error:
            self.show_error(str(error))

        except Exception:
            self.show_error(
                "An unexpected error occurred while creating "
                "your account. Please try again."
            )

        finally:
            self.registration_create_button.setEnabled(True)

    def clear_registration_fields(self):

        self.register_name.clear()
        self.register_username.clear()
        self.register_password.clear()
        self.register_confirm_password.clear()

        self.register_age.setValue(21)
        self.register_height_feet.setValue(5)
        self.register_height_inches.setValue(7)
        self.register_weight.setValue(65)

        self.register_activity.setCurrentIndex(0)
        self.register_goal.setCurrentIndex(0)

        self.register_sex_group.setExclusive(False)
        self.register_male_button.setChecked(False)
        self.register_female_button.setChecked(False)
        self.register_sex_group.setExclusive(True)

        for question_combo in self.registration_question_combos:
            question_combo.setCurrentIndex(0)

        for answer_input in self.registration_answer_inputs:
            answer_input.clear()

        self.registration_step = 0
        self.registration_steps.setCurrentIndex(0)
        self.update_registration_navigation()

    # --------------------------------------------------
    # PASSWORD RECOVERY PAGE
    # --------------------------------------------------

    def create_recovery_page(self):

        container, layout = self.create_page_container(
            "Reset Password",
            "First verify your security answers. "
            "Then you can choose a new password.",
        )

        self.recovery_username = QLineEdit()
        self.recovery_username.setPlaceholderText(
            "Enter your username"
        )

        username_form = QFormLayout()
        username_form.setSpacing(12)
        username_form.addRow(
            "Username",
            self.recovery_username
        )

        layout.addLayout(username_form)

        self.load_questions_button = QPushButton(
            "Load Security Questions"
        )
        self.load_questions_button.setObjectName(
            "secondaryButton"
        )
        self.load_questions_button.clicked.connect(
            self.load_recovery_questions
        )

        layout.addWidget(self.load_questions_button)

        self.recovery_verification_container = QWidget()
        verification_layout = QVBoxLayout(
            self.recovery_verification_container
        )
        verification_layout.setContentsMargins(0, 5, 0, 5)
        verification_layout.setSpacing(10)

        verification_heading = QLabel(
            "Step 1: Verify Your Identity"
        )
        verification_heading.setObjectName("sectionHeading")
        verification_layout.addWidget(verification_heading)

        self.recovery_question_labels = []
        self.recovery_answer_inputs = []

        for index in range(3):

            question_label = QLabel(
                f"Security Question {index + 1}"
            )
            question_label.setWordWrap(True)
            question_label.setObjectName("sectionHeading")

            answer_input = QLineEdit()
            answer_input.setPlaceholderText(
                "Enter your answer"
            )

            self.recovery_question_labels.append(
                question_label
            )
            self.recovery_answer_inputs.append(answer_input)

            verification_layout.addWidget(question_label)
            verification_layout.addWidget(answer_input)

        self.verify_answers_button = QPushButton(
            "Verify Answers"
        )
        self.verify_answers_button.setObjectName(
            "primaryButton"
        )
        self.verify_answers_button.clicked.connect(
            self.handle_verify_recovery
        )

        verification_layout.addWidget(
            self.verify_answers_button
        )

        self.recovery_verification_container.hide()
        layout.addWidget(
            self.recovery_verification_container
        )

        self.recovery_password_container = QWidget()
        password_layout = QVBoxLayout(
            self.recovery_password_container
        )
        password_layout.setContentsMargins(0, 10, 0, 5)
        password_layout.setSpacing(10)

        password_heading = QLabel(
            "Step 2: Create a New Password"
        )
        password_heading.setObjectName("sectionHeading")
        password_layout.addWidget(password_heading)

        self.recovery_password = QLineEdit()
        self.recovery_password.setPlaceholderText(
            "New password (minimum 8 characters)"
        )
        self.recovery_password.setEchoMode(
            QLineEdit.EchoMode.Password
        )

        self.recovery_confirm_password = QLineEdit()
        self.recovery_confirm_password.setPlaceholderText(
            "Enter your new password again"
        )
        self.recovery_confirm_password.setEchoMode(
            QLineEdit.EchoMode.Password
        )

        password_layout.addWidget(
            QLabel("New Password")
        )
        password_layout.addWidget(
            self.recovery_password
        )

        password_layout.addWidget(
            QLabel("Confirm New Password")
        )
        password_layout.addWidget(
            self.recovery_confirm_password
        )

        self.reset_button = QPushButton("Reset Password")
        self.reset_button.setObjectName("primaryButton")
        self.reset_button.clicked.connect(
            self.handle_password_recovery
        )

        password_layout.addWidget(self.reset_button)

        self.recovery_password_container.hide()
        layout.addWidget(self.recovery_password_container)

        back_button = QPushButton("Back to Login")
        back_button.setObjectName("linkButton")
        back_button.clicked.connect(
            self.return_to_login
        )

        layout.addWidget(back_button)

        return container

    def open_recovery_page(self):

        self.reset_recovery_state()
        self.login_tab.setChecked(True)
        self.register_tab.setChecked(False)
        self.pages.setCurrentWidget(self.recovery_page)
        self.update_auth_card_size()

    def load_recovery_questions(self):

        username = self.recovery_username.text().strip()

        if not username:
            self.show_error("Please enter your username.")
            return

        self.reset_recovery_state(clear_username=False)

        try:
            questions = self.auth_service.get_security_questions(
                username
            )

        except Exception:
            self.show_error(
                "Unable to load security questions. Please try again."
            )
            return

        if len(questions) != 3:
            self.show_error(
                "Unable to load recovery questions. "
                "Check your username and try again."
            )
            return

        self.recovery_questions = questions

        for index, question in enumerate(questions):

            self.recovery_question_labels[index].setText(
                question["question_text"]
            )

        for answer_input in self.recovery_answer_inputs:
            answer_input.clear()

        self.recovery_username.setText(username)
        self.recovery_username.setEnabled(False)

        self.load_questions_button.setEnabled(False)

        self.recovery_verification_container.show()
        self.recovery_password_container.hide()

    def handle_verify_recovery(self):

        if len(self.recovery_questions) != 3:
            self.show_error(
                "Please load your security questions first."
            )
            return

        username = self.recovery_username.text().strip()

        answers = {}

        for question, answer_input in zip(
            self.recovery_questions,
            self.recovery_answer_inputs,
        ):

            answer = answer_input.text()

            if not answer.strip():
                self.show_error(
                    "Please answer all three security questions."
                )
                return

            answers[question["question_key"]] = answer

        self.verify_answers_button.setEnabled(False)

        try:

            recovery_token = (
                self.auth_service.verify_security_answers(
                    username,
                    answers,
                )
            )

            if recovery_token is None:
                self.show_error(
                    "Security verification failed or recovery "
                    "is temporarily locked. Please check your "
                    "answers and try again."
                )
                return

            self.recovery_token = recovery_token
            self.recovery_verified_username = username.casefold()

            self.recovery_verification_container.hide()
            self.recovery_password_container.show()

            self.recovery_password.clear()
            self.recovery_confirm_password.clear()

            self.recovery_password.setFocus()

        except Exception:
            self.show_error(
                "An unexpected verification error occurred. "
                "Please try again."
            )

        finally:
            self.verify_answers_button.setEnabled(True)

    def handle_password_recovery(self):

        if (
            not self.recovery_token
            or not self.recovery_verified_username
        ):
            self.show_error(
                "Please verify your security answers first."
            )
            return

        username = self.recovery_username.text().strip()

        if username.casefold() != self.recovery_verified_username:
            self.show_error(
                "The verified account does not match."
            )
            return

        new_password = self.recovery_password.text()
        confirm_password = self.recovery_confirm_password.text()

        if new_password != confirm_password:
            self.show_error("Passwords do not match.")
            return

        try:

            success = self.auth_service.reset_password(
                username,
                self.recovery_token,
                new_password,
            )

            if success:

                NotificationDialog.success(
                    self,
                    "Password Reset",
                    "Your password has been reset successfully. "
                    "You can now sign in.",
                )

                self.return_to_login()

            else:

                self.recovery_token = None
                self.recovery_verified_username = None

                self.recovery_password_container.hide()
                self.recovery_verification_container.show()

                for answer_input in self.recovery_answer_inputs:
                    answer_input.clear()

                self.show_error(
                    "Your verification session has expired or is "
                    "invalid. Please verify your answers again."
                )

        except ValueError as error:
            self.show_error(str(error))

        except Exception:
            self.show_error(
                "An unexpected error occurred. Please try again."
            )

    def reset_recovery_state(self, clear_username=True):

        self.recovery_questions = []
        self.recovery_token = None
        self.recovery_verified_username = None

        self.recovery_verification_container.hide()
        self.recovery_password_container.hide()

        self.recovery_username.setEnabled(True)

        if clear_username:
            self.recovery_username.clear()

        self.load_questions_button.setEnabled(True)

        for answer_input in self.recovery_answer_inputs:
            answer_input.clear()

        for label, index in zip(
            self.recovery_question_labels,
            range(1, 4),
        ):
            label.setText(
                f"Security Question {index}"
            )

        self.recovery_password.clear()
        self.recovery_confirm_password.clear()

    def return_to_login(self):

        self.reset_recovery_state()
        self.set_auth_tab("login")

    # --------------------------------------------------
    # MESSAGE HELPERS
    # --------------------------------------------------

    def show_error(self, message):

        NotificationDialog.warning(
            self,
            "Authentication",
            message,
        )

    # --------------------------------------------------
    # STYLING
    # --------------------------------------------------

    def apply_styles(self):

        apply_theme(self)
