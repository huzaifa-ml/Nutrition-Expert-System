"""Branded modal notifications shared across the desktop application."""

from __future__ import annotations

from enum import Enum

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.nutrition_expert.ui.theme import application_icon
from src.nutrition_expert.ui.notification_sounds import NotificationSoundManager


class NotificationKind(Enum):
    SUCCESS = "success"
    ERROR = "error"
    WARNING = "warning"
    INFORMATION = "information"
    CONFIRMATION = "confirmation"


class NotificationGlyph(QWidget):
    """Small vector-drawn status symbol that does not depend on extra assets."""

    _STYLES = {
        NotificationKind.SUCCESS: ("✓", "#55B982"),
        NotificationKind.ERROR: ("×", "#E16D68"),
        NotificationKind.WARNING: ("!", "#E8A94A"),
        NotificationKind.INFORMATION: ("i", "#6DA9D8"),
        NotificationKind.CONFIRMATION: ("?", "#F4B93C"),
    }

    def __init__(self, kind: NotificationKind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(52, 52)
        self.setAccessibleName(f"{kind.value.capitalize()} notification")

    def paintEvent(self, event):
        del event
        glyph, color = self._STYLES[self.kind]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        badge = self.rect().adjusted(2, 2, -2, -2)
        fill = QColor(color)
        fill.setAlpha(36)
        painter.setPen(QPen(QColor(color), 1.4))
        painter.setBrush(fill)
        painter.drawEllipse(badge)

        font = painter.font()
        font.setBold(True)
        font.setPointSize(21)
        painter.setFont(font)
        painter.setPen(QColor(color))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, glyph)
        painter.end()


class NotificationDialog(QDialog):
    """Accessible charcoal-and-gold information or confirmation dialog."""

    def __init__(
        self,
        parent,
        title: str,
        message: str,
        kind: NotificationKind,
        confirmation: bool = False,
    ):
        super().__init__(parent)
        self.kind = kind
        self.confirmation = confirmation
        self.setObjectName("notificationDialog")
        self.setWindowTitle(title)
        self.setWindowIcon(application_icon())
        self.setModal(True)
        self.setMinimumWidth(420)
        self.setMaximumWidth(560)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)

        surface = QFrame(self)
        surface.setObjectName("notificationSurface")
        surface_layout = QVBoxLayout(surface)
        surface_layout.setContentsMargins(24, 22, 24, 20)
        surface_layout.setSpacing(18)

        heading_row = QHBoxLayout()
        heading_row.setSpacing(15)
        heading_row.addWidget(NotificationGlyph(kind), 0, Qt.AlignmentFlag.AlignTop)

        heading = QVBoxLayout()
        heading.setSpacing(6)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("notificationTitle")
        self.title_label.setWordWrap(True)
        self.title_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.message_label = QLabel(str(message))
        self.message_label.setObjectName("notificationMessage")
        self.message_label.setWordWrap(True)
        self.message_label.setTextFormat(Qt.TextFormat.PlainText)
        self.message_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.message_label.setAccessibleName("Notification details")

        message_scroll = QScrollArea()
        message_scroll.setObjectName("notificationMessageArea")
        message_scroll.setWidgetResizable(True)
        message_scroll.setFrameShape(QFrame.Shape.NoFrame)
        message_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        message_scroll.setMaximumHeight(280)
        message_scroll.setMinimumHeight(42)
        message_scroll.setWidget(self.message_label)

        heading.addWidget(self.title_label)
        heading.addWidget(message_scroll)
        heading_row.addLayout(heading, 1)
        surface_layout.addLayout(heading_row)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        actions.addStretch(1)

        if confirmation:
            self.no_button = QPushButton("No")
            self.no_button.setObjectName("notificationSecondaryButton")
            self.no_button.setAccessibleName("No, cancel")
            self.no_button.setAutoDefault(True)
            self.no_button.setDefault(True)
            self.no_button.clicked.connect(self.reject)

            self.yes_button = QPushButton("Yes")
            self.yes_button.setObjectName("notificationPrimaryButton")
            self.yes_button.setAccessibleName("Yes, continue")
            self.yes_button.setAutoDefault(False)
            self.yes_button.clicked.connect(self.accept)
            actions.addWidget(self.no_button)
            actions.addWidget(self.yes_button)
        else:
            self.ok_button = QPushButton("Got it")
            self.ok_button.setObjectName("notificationPrimaryButton")
            self.ok_button.setAccessibleName("Dismiss notification")
            self.ok_button.setAutoDefault(True)
            self.ok_button.setDefault(True)
            self.ok_button.clicked.connect(self.accept)
            actions.addWidget(self.ok_button)

        surface_layout.addLayout(actions)
        root.addWidget(surface)

        self.adjustSize()
        self._center_on_parent_or_screen()

    def _center_on_parent_or_screen(self):
        parent = self.parentWidget()
        if parent is not None:
            target = parent.window().frameGeometry()
            center = target.center()
        else:
            screen = QApplication.primaryScreen()
            if screen is None:
                return
            center = screen.availableGeometry().center()
        self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)

    @staticmethod
    def _show(parent, title, message, kind):
        if kind in {
            NotificationKind.SUCCESS,
            NotificationKind.WARNING,
            NotificationKind.ERROR,
        }:
            NotificationSoundManager.play(kind)
        NotificationDialog(parent, title, message, kind).exec()

    @staticmethod
    def success(parent, title, message):
        NotificationDialog._show(parent, title, message, NotificationKind.SUCCESS)

    @staticmethod
    def information(parent, title, message):
        NotificationDialog._show(
            parent, title, message, NotificationKind.INFORMATION
        )

    @staticmethod
    def warning(parent, title, message):
        NotificationDialog._show(parent, title, message, NotificationKind.WARNING)

    @staticmethod
    def error(parent, title, message):
        NotificationDialog._show(parent, title, message, NotificationKind.ERROR)

    @staticmethod
    def confirm(parent, title, message) -> bool:
        dialog = NotificationDialog(
            parent,
            title,
            message,
            NotificationKind.CONFIRMATION,
            confirmation=True,
        )
        return dialog.exec() == QDialog.DialogCode.Accepted
