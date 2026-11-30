import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from src.nutrition_expert.ui.notifications import (
    NotificationDialog,
    NotificationKind,
)


class TestNotificationDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_all_notification_kinds_create_branded_dialogs(self):
        for kind in NotificationKind:
            with self.subTest(kind=kind):
                dialog = NotificationDialog(
                    None,
                    "Example notification",
                    "A readable message for this notification type.",
                    kind,
                    confirmation=(kind is NotificationKind.CONFIRMATION),
                )
                self.assertEqual(dialog.title_label.text(), "Example notification")
                self.assertEqual(
                    dialog.message_label.text(),
                    "A readable message for this notification type.",
                )
                self.assertTrue(dialog.windowIcon().isNull() is False)
                self.assertGreaterEqual(dialog.minimumWidth(), 400)
                dialog.close()

    def test_enter_accepts_an_information_notification(self):
        dialog = NotificationDialog(
            None,
            "Saved",
            "The profile was saved.",
            NotificationKind.SUCCESS,
        )
        QTimer.singleShot(0, lambda: QTest.keyClick(dialog, Qt.Key.Key_Return))
        self.assertEqual(dialog.exec(), QDialog.DialogCode.Accepted)

    def test_escape_and_no_cancel_confirmation(self):
        escaped = NotificationDialog(
            None,
            "Delete entry",
            "This asks before deleting an entry.",
            NotificationKind.CONFIRMATION,
            confirmation=True,
        )
        QTimer.singleShot(0, lambda: QTest.keyClick(escaped, Qt.Key.Key_Escape))
        self.assertEqual(escaped.exec(), QDialog.DialogCode.Rejected)

        no_clicked = NotificationDialog(
            None,
            "Delete entry",
            "This asks before deleting an entry.",
            NotificationKind.CONFIRMATION,
            confirmation=True,
        )
        QTimer.singleShot(0, no_clicked.no_button.click)
        self.assertEqual(no_clicked.exec(), QDialog.DialogCode.Rejected)

    def test_yes_accepts_confirmation(self):
        dialog = NotificationDialog(
            None,
            "Delete entry",
            "This asks before deleting an entry.",
            NotificationKind.CONFIRMATION,
            confirmation=True,
        )
        QTimer.singleShot(0, dialog.yes_button.click)
        self.assertEqual(dialog.exec(), QDialog.DialogCode.Accepted)


if __name__ == "__main__":
    unittest.main()
