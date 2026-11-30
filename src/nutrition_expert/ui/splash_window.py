"""Premium launch splash for the Nutrition Expert System."""

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
)

from src.nutrition_expert.ui.theme import ASSETS_DIR


class SplashCard(QFrame):
    """Draw the reference's subtle botanical and golden-light backdrop."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("splashCard")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    @staticmethod
    def _leaf_path(x, y, length, width, angle=0):
        path = QPainterPath()
        path.moveTo(0, 0)
        path.cubicTo(width * 0.45, -length * 0.28,
                     width * 0.72, -length * 0.76, 0, -length)
        path.cubicTo(-width * 0.72, -length * 0.76,
                     -width * 0.45, -length * 0.28, 0, 0)
        from PySide6.QtGui import QTransform
        transform = QTransform()
        transform.translate(x, y)
        transform.rotate(angle)
        path = transform.map(path)
        return path

    def paintEvent(self, event):
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = self.rect().adjusted(1, 1, -1, -1)
        corner = 22.0
        panel_path = QPainterPath()
        panel_path.addRoundedRect(bounds, corner, corner)

        base = QLinearGradient(0, bounds.top(), bounds.width(), bounds.height())
        base.setColorAt(0.0, QColor("#19191C"))
        base.setColorAt(0.47, QColor("#111114"))
        base.setColorAt(1.0, QColor("#171411"))
        painter.fillPath(panel_path, base)

        painter.save()
        painter.setClipPath(panel_path)

        glow = QRadialGradient(bounds.right() * 0.84, bounds.bottom() * 0.92,
                               bounds.width() * 0.63)
        glow.setColorAt(0.0, QColor(178, 119, 39, 44))
        glow.setColorAt(0.48, QColor(119, 78, 26, 17))
        glow.setColorAt(1.0, QColor(119, 78, 26, 0))
        painter.fillRect(bounds, glow)

        left_glow = QRadialGradient(bounds.left() + bounds.width() * 0.04,
                                    bounds.top() + bounds.height() * 0.33,
                                    bounds.width() * 0.5)
        left_glow.setColorAt(0.0, QColor(255, 230, 179, 12))
        left_glow.setColorAt(1.0, QColor(255, 230, 179, 0))
        painter.fillRect(bounds, left_glow)

        # A large, barely visible curved leaf form echoes the left-side shape
        # in the reference while leaving the central branding unobstructed.
        abstract = QPainterPath()
        abstract.moveTo(bounds.left() - 35, bounds.top() + bounds.height() * .13)
        abstract.cubicTo(bounds.width() * .24, bounds.top() + bounds.height() * .08,
                         bounds.width() * .20, bounds.top() + bounds.height() * .40,
                         bounds.width() * .23, bounds.top() + bounds.height() * .61)
        abstract.cubicTo(bounds.width() * .04, bounds.top() + bounds.height() * .43,
                         bounds.left() + 14, bounds.top() + bounds.height() * .24,
                         bounds.left() - 35, bounds.top() + bounds.height() * .13)
        painter.fillPath(abstract, QColor(211, 178, 116, 9))

        # Botanical sprig at the lower-left corner.
        stem = QPainterPath()
        stem.moveTo(bounds.left() + 25, bounds.bottom() + 24)
        stem.cubicTo(bounds.left() + 55, bounds.bottom() - 85,
                     bounds.left() + 24, bounds.bottom() - 175,
                     bounds.left() + 64, bounds.bottom() - 270)
        painter.setPen(QPen(QColor(193, 148, 75, 35), 2.0))
        painter.drawPath(stem)
        leaf_specs = (
            (bounds.left() + 48, bounds.bottom() - 75, 104, 34, -39),
            (bounds.left() + 41, bounds.bottom() - 128, 119, 38, 38),
            (bounds.left() + 55, bounds.bottom() - 191, 104, 34, -39),
            (bounds.left() + 62, bounds.bottom() - 233, 82, 28, 35),
            (bounds.left() + 20, bounds.bottom() - 32, 96, 32, -47),
        )
        for index, spec in enumerate(leaf_specs):
            leaf = self._leaf_path(*spec)
            painter.fillPath(leaf, QColor(183, 139, 68, 42 if index < 3 else 29))
            painter.setPen(QPen(QColor(193, 148, 75, 23), 1.0))
            painter.drawPath(leaf)

        # Golden light threads sweep along the lower and right edges.
        light_paths = []
        first = QPainterPath()
        first.moveTo(bounds.left() + bounds.width() * .08, bounds.bottom() + 12)
        first.cubicTo(bounds.width() * .24, bounds.height() * .78,
                      bounds.width() * .72, bounds.height() * .91,
                      bounds.width() * .98, bounds.height() * .60)
        light_paths.append(first)
        second = QPainterPath()
        second.moveTo(bounds.width() * .50, bounds.bottom() + 25)
        second.cubicTo(bounds.width() * .74, bounds.height() * .88,
                       bounds.width() * .89, bounds.height() * .80,
                       bounds.right() + 25, bounds.height() * .69)
        light_paths.append(second)
        third = QPainterPath()
        third.moveTo(bounds.width() * .70, bounds.bottom() + 12)
        third.cubicTo(bounds.width() * .82, bounds.height() * .93,
                       bounds.width() * .98, bounds.height() * .87,
                       bounds.right() + 10, bounds.height() * .81)
        light_paths.append(third)

        for path, width, alpha in ((light_paths[0], 8.0, 10),
                                   (light_paths[0], 2.0, 42),
                                   (light_paths[1], 5.0, 12),
                                   (light_paths[1], 1.4, 38),
                                   (light_paths[2], 1.0, 27)):
            painter.setPen(QPen(QColor(239, 175, 67, alpha), width,
                                Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(path)

        painter.restore()
        border = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
        border.setColorAt(0.0, QColor("#66563F"))
        border.setColorAt(0.50, QColor("#43392B"))
        border.setColorAt(1.0, QColor("#74603E"))
        painter.setPen(QPen(border, 1.25))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(bounds, corner, corner)
        painter.end()


class SplashWindow(QDialog):
    """A frameless, screen-centered launch window with a polished progress cue."""

    animation_finished = Signal()
    user_closed = Signal()

    ANIMATION_DURATION_MS = 2600

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("splashWindow")
        self.setWindowTitle("Nutrition Expert System")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Window
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._transition_close = False
        self._animation_started = False
        self._animation_completed = False
        self._maximized_before = False
        self._drag_position = None

        self.card = SplashCard(self)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(44)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(0, 0, 0, 205))
        self.card.setGraphicsEffect(shadow)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.addWidget(self.card)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(32, 14, 32, 32)
        card_layout.setSpacing(0)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(7)
        toolbar.addStretch(1)
        self.minimize_button = self._control_button("−", "Minimize")
        self.maximize_button = self._control_button("□", "Maximize")
        self.close_button = self._control_button("×", "Close")
        self.close_button.setObjectName("splashCloseButton")
        self.minimize_button.clicked.connect(self.showMinimized)
        self.maximize_button.clicked.connect(self._toggle_maximize)
        self.close_button.clicked.connect(self.close)
        toolbar.addWidget(self.minimize_button)
        toolbar.addWidget(self.maximize_button)
        toolbar.addWidget(self.close_button)

        self.drag_region = QFrame()
        self.drag_region.setObjectName("splashDragRegion")
        self.drag_region.setFixedHeight(32)
        self.drag_region.setLayout(toolbar)
        self.drag_region.mousePressEvent = self._start_drag
        self.drag_region.mouseMoveEvent = self._move_drag
        self.drag_region.mouseReleaseEvent = self._stop_drag
        card_layout.addWidget(self.drag_region)

        card_layout.addStretch(4)

        self.logo = QLabel()
        self.logo.setObjectName("splashLogo")
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_path = ASSETS_DIR / "images" / "branding" / "nutrition-apple.svg"
        self.logo.setPixmap(self._load_logo(logo_path))
        card_layout.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignHCenter)

        card_layout.addSpacing(22)
        self.title = QLabel("Nutrition\nExpert System")
        self.title.setObjectName("splashTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setWordWrap(True)
        card_layout.addWidget(self.title, 0, Qt.AlignmentFlag.AlignHCenter)

        card_layout.addSpacing(20)
        self.tagline = QLabel("Smarter Nutrition. Healthier You.")
        self.tagline.setObjectName("splashTagline")
        self.tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(self.tagline, 0, Qt.AlignmentFlag.AlignHCenter)

        card_layout.addStretch(3)

        self.progress = QProgressBar()
        self.progress.setObjectName("splashProgress")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(15)
        self.progress.setMinimumWidth(240)
        self.progress.setMaximumWidth(700)
        self.progress.setSizePolicy(QSizePolicy.Policy.Expanding,
                                    QSizePolicy.Policy.Fixed)
        card_layout.addWidget(self.progress, 0, Qt.AlignmentFlag.AlignHCenter)

        card_layout.addSpacing(18)
        self.status = QLabel("Initializing...")
        self.status.setObjectName("splashStatus")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(self.status)
        card_layout.addStretch(3)

        self.animation = QPropertyAnimation(self.progress, b"value", self)
        self.animation.setDuration(self.ANIMATION_DURATION_MS)
        self.animation.setStartValue(0)
        self.animation.setEndValue(100)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.animation.finished.connect(self._finish_animation)

        self._size_and_center()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "progress"):
            card_width = self.card.width() or self.width() - 40
            self.progress.setFixedWidth(
                min(700, max(240, int(card_width * 0.68)))
            )

    @staticmethod
    def _load_logo(path: Path):
        from PySide6.QtGui import QPixmap

        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return QPixmap()
        return pixmap.scaled(
            112, 112,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def _size_and_center(self):
        from PySide6.QtGui import QGuiApplication

        screen = QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        if available is None:
            self.resize(680, 780)
            return

        height = min(820, int(available.height() * 0.84))
        height = max(470, height)
        width = int(height * 0.86)
        width = min(width, int(available.width() * 0.84))
        height = min(height, int(width / 0.86))
        self.resize(width, height)
        self.move(
            available.x() + (available.width() - width) // 2,
            available.y() + (available.height() - height) // 2,
        )

    @staticmethod
    def _control_button(text, tooltip):
        button = QToolButton()
        button.setObjectName("splashWindowControl")
        button.setText(text)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    @property
    def animation_completed(self):
        return self._animation_completed

    def start_animation(self):
        if self._animation_started or self._animation_completed:
            return
        self._animation_started = True
        self.animation.start()

    def _finish_animation(self):
        self._animation_completed = True
        self.animation_finished.emit()

    def _toggle_maximize(self):
        if self.isMaximized():
            self.showNormal()
            self.maximize_button.setText("□")
            self.maximize_button.setToolTip("Maximize")
            self.maximize_button.setAccessibleName("Maximize")
        else:
            self.showMaximized()
            self.maximize_button.setText("❐")
            self.maximize_button.setToolTip("Restore")
            self.maximize_button.setAccessibleName("Restore")

    def _start_drag(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self.isMaximized():
            self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        event.ignore()

    def _move_drag(self, event):
        if (self._drag_position is not None
                and event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()
            return
        event.ignore()

    def _stop_drag(self, event):
        self._drag_position = None
        event.accept()

    def close_for_transition(self):
        """Close after navigation without treating it as an app exit request."""

        self._transition_close = True
        self.close()

    def closeEvent(self, event):
        if not self._transition_close:
            self.user_closed.emit()
        event.accept()
