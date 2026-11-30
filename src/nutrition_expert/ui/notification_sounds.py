"""Centralized, optional sound feedback for custom notifications."""

from __future__ import annotations

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtWidgets import QApplication

from src.nutrition_expert.ui.theme import ASSETS_DIR

class NotificationSoundManager:
    """Preloads and reuses subtle notification sounds without blocking UI."""

    SETTINGS_ORGANIZATION = "NutritionExpertSystem"
    SETTINGS_APPLICATION = "NutritionExpertSystem"
    SETTINGS_KEY = "notifications/sounds_enabled"
    SOUND_FILES = {
        "success": "success.wav",
        "warning": "warning.wav",
        "error": "error.wav",
    }
    _instance = None

    def __init__(self):
        self._settings = QSettings(
            self.SETTINGS_ORGANIZATION,
            self.SETTINGS_APPLICATION,
        )
        self._enabled = self._settings.value(
            self.SETTINGS_KEY,
            True,
            type=bool,
        )
        self._effects = {}
        self._audio_available = False

        if QApplication.instance() is None:
            return

        try:
            from PySide6.QtMultimedia import QSoundEffect

            sound_directory = ASSETS_DIR / "sounds"
            for kind, filename in self.SOUND_FILES.items():
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(sound_directory / filename)))
                effect.setVolume(0.16)
                self._effects[kind] = effect
            self._audio_available = bool(self._effects)
        except Exception:
            # Missing multimedia plugins or audio devices must not affect the
            # visual notification flow.
            self._effects.clear()

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def is_enabled(cls):
        return cls.instance()._enabled

    @classmethod
    def set_enabled(cls, enabled):
        manager = cls.instance()
        manager._enabled = bool(enabled)
        try:
            manager._settings.setValue(manager.SETTINGS_KEY, manager._enabled)
            manager._settings.sync()
        except Exception:
            # The in-memory value still applies for the current run if QSettings
            # cannot persist the preference.
            pass

    @classmethod
    def play(cls, kind):
        manager = cls.instance()
        if not manager._enabled or not manager._audio_available:
            return False

        effect = manager._effects.get(getattr(kind, "value", kind))
        if effect is None:
            return False

        try:
            if effect.isPlaying():
                return False
            effect.play()
            return True
        except Exception:
            # Sound is an enhancement only; playback failure is intentionally
            # silent so callers can always show the visual dialog.
            return False


__all__ = ["NotificationSoundManager"]
