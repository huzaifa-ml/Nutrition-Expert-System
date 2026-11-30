"""Shared visual system for the Nutrition Expert System desktop UI."""

from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication

from src.nutrition_expert.core.app_paths import resource_root

ROOT = resource_root()
ASSETS_DIR = ROOT / "assets"
STYLESHEET_PATH = ASSETS_DIR / "theme.qss"
APPLICATION_ICON_PATH = ASSETS_DIR / "images" / "branding" / "nutrition-expert-system.ico"
IMAGE_DIRS = (
    ASSETS_DIR / "images",
    ASSETS_DIR / "images" / "branding",
    ASSETS_DIR / "images" / "onboarding",
    ASSETS_DIR / "images" / "dashboard",
    ASSETS_DIR / "images" / "recommendations",
    ASSETS_DIR / "images" / "food",
)

COLORS = {
    "background": "#110D0A",
    "surface": "#1D1A16",
    "card": "#25211C",
    "elevated": "#302A22",
    "accent": "#F4B93C",
    "accent_hover": "#FFD16A",
    "text": "#F1EEE9",
    "secondary_text": "#AAA49A",
    "muted": "#777168",
    "border": "#40392F",
    "success": "#55B982",
    "warning": "#E8A94A",
    "error": "#E16D68",
    "information": "#6DA9D8",
}


def application_icon():
    """Return the official app icon from the existing brand asset."""

    if APPLICATION_ICON_PATH.is_file():
        return QIcon(str(APPLICATION_ICON_PATH))
    return QIcon(str(ASSETS_DIR / "images" / "branding" / "nutrition-apple.svg"))


def load_stylesheet():
    """Read the editable QSS file, returning an empty style on read errors."""

    try:
        return STYLESHEET_PATH.read_text(encoding="utf-8")
    except OSError:
        return ""


def apply_theme(target=None):
    """Apply the shared application stylesheet."""

    app = target if isinstance(target, QApplication) else QApplication.instance()
    if app is not None:
        # QFontDatabase can be empty in some packaged/headless Windows runs.
        # Load a system font file when present so QSS text never degrades to
        # missing-glyph boxes in those environments.
        windows_fonts = Path("C:/Windows/Fonts")
        if not QFontDatabase.families() and windows_fonts.is_dir():
            for font_file in (
                "segoeui.ttf",
                "aptos.ttf",
                "arial.ttf",
            ):
                path = windows_fonts / font_file
                if path.is_file():
                    QFontDatabase.addApplicationFont(str(path))
                    if QFontDatabase.families():
                        break
        available = {
            family.casefold(): family
            for family in QFontDatabase.families()
        }
        font_family = next(
            (
                available[preferred.casefold()]
                for preferred in ("Inter", "Segoe UI", "Aptos")
                if preferred.casefold() in available
            ),
            app.font().family(),
        )
        app.setFont(QFont(font_family, 10))
        app.setStyleSheet(load_stylesheet())


class LiveThemeWatcher:
    """Reload QSS and refresh image-bearing pages during development."""

    def __init__(self, app):
        self.app = app
        self.watcher = QFileSystemWatcher(app)
        self.reload_timer = QTimer(app)
        self.reload_timer.setSingleShot(True)
        self.reload_timer.setInterval(120)
        self.reload_timer.timeout.connect(self.reload_assets)
        self.watcher.fileChanged.connect(self.schedule_reload)
        self.watcher.directoryChanged.connect(self.schedule_reload)
        self._watch_existing_paths()

    def _watch_existing_paths(self):
        paths = [STYLESHEET_PATH]
        paths.extend(path for path in IMAGE_DIRS if path.is_dir())
        for directory in IMAGE_DIRS:
            if directory.is_dir():
                paths.extend(
                    item for item in directory.iterdir()
                    if item.is_file()
                )
        existing = [str(path) for path in paths if path.exists()]
        if existing:
            self.watcher.addPaths(existing)

    def schedule_reload(self, _path=None):
        self.reload_timer.start()

    def reload_assets(self):
        apply_theme(self.app)
        # Image consumers expose refresh_assets() so they can reload QPixmaps
        # after an image file is replaced while the application is open.
        for window in self.app.topLevelWidgets():
            for widget in window.findChildren(QObject):
                refresh = getattr(widget, "refresh_assets", None)
                if callable(refresh):
                    refresh()
        self._watch_existing_paths()


def install_live_theme_watcher(app):
    """Enable QSS and image refresh for the opt-in development workflow."""

    watcher = LiveThemeWatcher(app)
    app._nutrition_live_theme_watcher = watcher
    return watcher
