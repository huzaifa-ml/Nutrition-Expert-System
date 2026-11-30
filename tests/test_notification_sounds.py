import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QDialog

from src.nutrition_expert.ui.notification_sounds import (
    NotificationSoundManager,
)
from src.nutrition_expert.ui.notifications import (
    NotificationDialog,
    NotificationKind,
)


class SettingsStore:
    values = {}

    def __init__(self, *_args):
        pass

    def value(self, key, default=None, type=None):
        value = self.values.get(key, default)
        return type(value) if type is not None else value

    def setValue(self, key, value):
        self.values[key] = value

    def sync(self):
        pass


class FakeSoundEffect:
    instances = []

    def __init__(self):
        self.playing = False
        self.play_calls = 0
        self.volume = None
        self.source = None
        self.raise_on_play = False
        type(self).instances.append(self)

    def setSource(self, source):
        self.source = source

    def setVolume(self, volume):
        self.volume = volume

    def isPlaying(self):
        return self.playing

    def play(self):
        self.play_calls += 1
        if self.raise_on_play:
            raise RuntimeError("No audio backend")
        self.playing = True


class TestNotificationSounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        SettingsStore.values = {}
        FakeSoundEffect.instances = []
        NotificationSoundManager._instance = None
        self.multimedia_patch = patch(
            "PySide6.QtMultimedia.QSoundEffect",
            FakeSoundEffect,
        )
        self.multimedia_patch.start()
        self.settings_patch = patch(
            "src.nutrition_expert.ui.notification_sounds.QSettings",
            SettingsStore,
        )
        self.settings_patch.start()

    def tearDown(self):
        NotificationSoundManager._instance = None
        self.settings_patch.stop()
        self.multimedia_patch.stop()

    def test_manager_preloads_success_warning_and_error_effects(self):
        manager = NotificationSoundManager.instance()

        self.assertTrue(manager._audio_available)
        self.assertEqual(set(manager._effects), {"success", "warning", "error"})
        self.assertEqual(len(FakeSoundEffect.instances), 3)
        self.assertTrue(all(effect.volume == 0.16 for effect in FakeSoundEffect.instances))
        self.assertTrue(all(effect.source.isLocalFile() for effect in FakeSoundEffect.instances))

    def test_success_warning_and_error_notifications_play_once(self):
        manager = NotificationSoundManager.instance()
        for kind in (
            NotificationKind.SUCCESS,
            NotificationKind.WARNING,
            NotificationKind.ERROR,
        ):
            with self.subTest(kind=kind):
                effect = manager._effects[kind.value]
                effect.playing = False
                self.assertTrue(NotificationSoundManager.play(kind))
                self.assertEqual(effect.play_calls, 1)
                self.assertFalse(NotificationSoundManager.play(kind))
                self.assertEqual(effect.play_calls, 1)

    def test_information_and_confirmation_notifications_are_silent(self):
        with patch.object(NotificationSoundManager, "play") as play, patch.object(
            NotificationDialog,
            "exec",
            return_value=QDialog.DialogCode.Accepted,
        ):
            NotificationDialog.information(None, "Info", "Details")
            self.assertTrue(NotificationDialog.confirm(None, "Confirm", "Continue?"))

        play.assert_not_called()

    def test_static_notification_types_play_expected_sound_and_keep_dialog(self):
        with patch.object(
            NotificationSoundManager,
            "play",
            return_value=True,
        ) as play, patch.object(
            NotificationDialog,
            "exec",
            return_value=QDialog.DialogCode.Accepted,
        ) as execute:
            NotificationDialog.success(None, "Success", "Saved")
            NotificationDialog.warning(None, "Warning", "Review")
            NotificationDialog.error(None, "Error", "Failed")
            NotificationDialog.information(None, "Info", "Details")

        self.assertEqual(
            [call.args[0] for call in play.call_args_list],
            [NotificationKind.SUCCESS, NotificationKind.WARNING, NotificationKind.ERROR],
        )
        self.assertEqual(execute.call_count, 4)

    def test_setting_defaults_on_and_persists_across_manager_recreation(self):
        self.assertTrue(NotificationSoundManager.is_enabled())
        NotificationSoundManager.set_enabled(False)
        self.assertFalse(NotificationSoundManager.is_enabled())
        self.assertFalse(
            SettingsStore.values[NotificationSoundManager.SETTINGS_KEY]
        )

        NotificationSoundManager._instance = None
        self.assertFalse(NotificationSoundManager.is_enabled())

    def test_disabled_setting_prevents_playback(self):
        NotificationSoundManager.set_enabled(False)
        self.assertFalse(
            NotificationSoundManager.play(NotificationKind.SUCCESS)
        )
        self.assertEqual(FakeSoundEffect.instances[0].play_calls, 0)

    def test_playback_failure_does_not_prevent_visual_notification(self):
        manager = NotificationSoundManager.instance()
        manager._effects["error"].raise_on_play = True
        self.assertFalse(
            NotificationSoundManager.play(NotificationKind.ERROR)
        )

        with patch.object(
            NotificationSoundManager,
            "play",
            return_value=False,
        ) as play, patch.object(
            NotificationDialog,
            "exec",
            return_value=QDialog.DialogCode.Accepted,
        ) as execute:
            NotificationDialog.error(None, "Error", "Still visible")

        play.assert_called_once_with(NotificationKind.ERROR)
        execute.assert_called_once()

    def test_missing_audio_module_keeps_manager_and_notification_usable(self):
        NotificationSoundManager._instance = None
        with patch(
            "builtins.__import__",
            side_effect=ImportError("Qt Multimedia unavailable"),
        ):
            manager = NotificationSoundManager()

        self.assertFalse(manager._audio_available)
        self.assertEqual(manager._effects, {})


if __name__ == "__main__":
    unittest.main()
