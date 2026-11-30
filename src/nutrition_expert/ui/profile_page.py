
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFormLayout,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QLineEdit,
    QSpinBox,
    QDoubleSpinBox,
    QComboBox,
    QFrame,
    QCheckBox,
)

from src.nutrition_expert.services.user_profile_service import (
    UserProfileService,
)
from src.nutrition_expert.services.dietary_preference_service import (
    DietaryPreferenceService,
)
from src.nutrition_expert.ui.notifications import NotificationDialog


from src.nutrition_expert.ui.theme import apply_theme

class ProfileDialog(QDialog):
    """Dialog for editing the authenticated user's own profile."""

    def __init__(self, parent=None, profile=None):
        super().__init__(parent)

        if profile is None:
            raise ValueError("An existing profile is required.")

        self.profile = profile

        self.setWindowTitle("Edit My Profile")
        self.setMinimumWidth(450)

        self.setup_ui()
        self.load_profile()

    def setup_ui(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(18)

        heading = QLabel("Update Your Nutrition Profile")
        heading.setObjectName("dialog_title")

        layout.addWidget(heading)

        form = QFormLayout()
        form.setSpacing(13)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter your full name")

        self.age_input = QSpinBox()
        self.age_input.setRange(18, 60)

        self.sex_input = QComboBox()
        self.sex_input.addItem("Male", "male")
        self.sex_input.addItem("Female", "female")

        # Height is entered in feet and inches.
        self.height_feet_input = QSpinBox()
        self.height_feet_input.setRange(1, 8)
        self.height_feet_input.setSuffix(" ft")

        self.height_inches_input = QSpinBox()
        self.height_inches_input.setRange(0, 11)
        self.height_inches_input.setSuffix(" in")

        height_layout = QHBoxLayout()
        height_layout.setSpacing(8)
        height_layout.addWidget(self.height_feet_input)
        height_layout.addWidget(self.height_inches_input)

        height_widget = QWidget()
        height_widget.setLayout(height_layout)

        self.weight_input = QDoubleSpinBox()
        self.weight_input.setRange(20, 300)
        self.weight_input.setDecimals(1)
        self.weight_input.setSuffix(" kg")

        self.activity_input = QComboBox()
        self.activity_input.addItem("Sedentary", "sedentary")
        self.activity_input.addItem("Lightly Active", "light")
        self.activity_input.addItem(
            "Moderately Active", "moderate"
        )
        self.activity_input.addItem("Very Active", "very_active")
        self.activity_input.addItem("Extra Active", "extra_active")

        self.goal_input = QComboBox()
        self.goal_input.addItem(
            "Weight Maintenance", "maintenance"
        )
        self.goal_input.addItem(
            "Healthy Weight Gain", "weight_gain"
        )
        self.goal_input.addItem(
            "Gradual Weight Loss", "weight_loss"
        )
        self.goal_input.addItem(
            "Sports Nutrition", "sports_nutrition"
        )

        form.addRow("Full Name:", self.name_input)
        form.addRow("Age:", self.age_input)
        form.addRow("Sex:", self.sex_input)
        form.addRow("Height:", height_widget)
        form.addRow("Weight:", self.weight_input)
        form.addRow("Activity Level:", self.activity_input)
        form.addRow("Nutrition Goal:", self.goal_input)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

        apply_theme(self)

    def load_profile(self):

        self.name_input.setText(self.profile["name"])
        self.age_input.setValue(self.profile["age"])

        self.set_combo_value(
            self.sex_input,
            self.profile["sex"],
        )

        # Convert stored centimetres into feet and inches.
        total_inches = round(
            float(self.profile["height_cm"]) / 2.54
        )

        feet, inches = divmod(total_inches, 12)

        self.height_feet_input.setValue(feet)
        self.height_inches_input.setValue(inches)

        self.weight_input.setValue(
            self.profile["weight_kg"]
        )

        self.set_combo_value(
            self.activity_input,
            self.profile["activity_level"],
        )

        self.set_combo_value(
            self.goal_input,
            self.profile["goal"],
        )

    @staticmethod
    def set_combo_value(combo, value):

        index = combo.findData(value)

        if index >= 0:
            combo.setCurrentIndex(index)

    def validate_and_accept(self):

        if not self.name_input.text().strip():
            NotificationDialog.warning(
                self,
                "Validation Error",
                "Please enter your name.",
            )
            return

        total_inches = (
            self.height_feet_input.value() * 12
            + self.height_inches_input.value()
        )

        height_cm = total_inches * 2.54

        if not 50 <= height_cm <= 250:
            NotificationDialog.warning(
                self,
                "Validation Error",
                "Please enter a valid height between 50 cm and 250 cm.",
            )
            return

        self.accept()

    def get_profile_data(self):

        total_inches = (
            self.height_feet_input.value() * 12
            + self.height_inches_input.value()
        )

        height_cm = total_inches * 2.54

        return {
            "name": self.name_input.text().strip(),
            "age": self.age_input.value(),
            "sex": self.sex_input.currentData(),
            "height_cm": round(height_cm, 2),
            "weight_kg": self.weight_input.value(),
            "activity_level": self.activity_input.currentData(),
            "goal": self.goal_input.currentData(),
        }


class MyProfilePage(QWidget):
    """Displays and updates only the currently authenticated user's profile."""

    account_deleted = Signal()

    def __init__(
        self,
        session_manager,
        database_manager=None,
        parent=None,
        authentication_service=None,
    ):
        super().__init__(parent)

        if session_manager is None:
            raise RuntimeError(
                "An authenticated session manager is required."
            )

        self.session_manager = session_manager
        self.authentication_service = authentication_service

        self.profile_service = UserProfileService(
            database_manager=database_manager,
            session_manager=session_manager,
        )
        self.preference_service = DietaryPreferenceService(
            database_manager=database_manager,
            session_manager=session_manager,
        )

        self.user_id = (
            self.session_manager.get_current_user_id()
        )

        if self.user_id is None:
            raise RuntimeError(
                "Please log in before accessing your profile."
            )

        self.profile = None

        self.setup_ui()
        self.load_profile()

    # --------------------------------------------------
    # USER INTERFACE
    # --------------------------------------------------

    def setup_ui(self):

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 10, 0, 0)
        main_layout.setSpacing(20)

        overview = QFrame()
        overview.setObjectName("profileOverviewCard")
        overview_layout = QHBoxLayout(overview)
        overview_layout.setContentsMargins(22, 18, 22, 18)
        overview_layout.setSpacing(16)
        self.avatar_label = QLabel("U")
        self.avatar_label.setObjectName("profileAvatar")
        self.avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar_label.setFixedSize(58, 58)
        identity = QVBoxLayout()
        self.overview_name = QLabel("Your Profile")
        self.overview_name.setObjectName("profileOverviewName")
        self.overview_subtitle = QLabel("Personal nutrition information")
        self.overview_subtitle.setObjectName("profile_description")
        identity.addWidget(self.overview_name)
        identity.addWidget(self.overview_subtitle)
        overview_layout.addWidget(self.avatar_label)
        overview_layout.addLayout(identity, 1)
        main_layout.addWidget(overview)

        profile_card = QFrame()
        profile_card.setObjectName("profile_card")

        card_layout = QVBoxLayout(profile_card)
        card_layout.setContentsMargins(25, 25, 25, 25)
        card_layout.setSpacing(18)

        heading_layout = QHBoxLayout()

        heading = QLabel("Personal Information")
        heading.setObjectName("card_heading")

        heading_layout.addWidget(heading)
        heading_layout.addStretch()

        self.edit_button = QPushButton("Edit Profile")
        self.edit_button.setObjectName("primary_button")
        self.edit_button.clicked.connect(self.edit_profile)

        heading_layout.addWidget(self.edit_button)

        card_layout.addLayout(heading_layout)

        self.name_label = self.create_value_label()
        self.age_label = self.create_value_label()
        self.sex_label = self.create_value_label()
        self.height_label = self.create_value_label()
        self.weight_label = self.create_value_label()
        self.activity_label = self.create_value_label()
        self.goal_label = self.create_value_label()

        info_grid = QGridLayout()
        info_grid.setContentsMargins(0, 0, 0, 0)
        info_grid.setHorizontalSpacing(14)
        info_grid.setVerticalSpacing(12)
        profile_fields = (
            ("Full Name", self.name_label),
            ("Age", self.age_label),
            ("Sex", self.sex_label),
            ("Height", self.height_label),
            ("Weight", self.weight_label),
            ("Activity Level", self.activity_label),
        )
        for index, (field_name, value_label) in enumerate(profile_fields):
            info_grid.addWidget(
                self.create_profile_info_item(field_name, value_label),
                index // 2,
                index % 2,
            )
        info_grid.setColumnStretch(0, 1)
        info_grid.setColumnStretch(1, 1)
        card_layout.addLayout(info_grid)

        main_layout.addWidget(profile_card)

        goal_card = QFrame()
        goal_card.setObjectName("profile_card")
        goal_layout = QVBoxLayout(goal_card)
        goal_layout.setContentsMargins(25, 20, 25, 20)
        goal_layout.setSpacing(12)
        goal_heading = QLabel("Nutrition Goals & Preferences")
        goal_heading.setObjectName("card_heading")
        goal_layout.addWidget(goal_heading)
        self.add_profile_row(goal_layout, "Nutrition Goal", self.goal_label)
        self.preferences_label = self.create_value_label()
        self.add_profile_row(goal_layout, "Dietary Preferences", self.preferences_label)
        main_layout.addWidget(goal_card)

        notice = QFrame()
        notice.setObjectName("notice_card")

        notice_layout = QVBoxLayout(notice)
        notice_layout.setContentsMargins(18, 15, 18, 15)

        notice_heading = QLabel("Your Account Privacy")
        notice_heading.setObjectName("notice_heading")

        notice_description = QLabel(
            "Your nutrition profile is private to your account. "
            "Only your own profile information is displayed here."
        )
        notice_description.setObjectName("notice_description")
        notice_description.setWordWrap(True)

        notice_layout.addWidget(notice_heading)
        notice_layout.addWidget(notice_description)

        main_layout.addWidget(notice)

        danger_zone = QFrame()
        danger_zone.setObjectName("dangerZoneCard")
        danger_layout = QVBoxLayout(danger_zone)
        danger_layout.setContentsMargins(22, 18, 22, 18)
        danger_layout.setSpacing(10)

        danger_heading = QLabel("Danger Zone")
        danger_heading.setObjectName("dangerZoneTitle")
        danger_description = QLabel(
            "Permanently deleting your account removes your profile and "
            "associated records, including meal logs, saved plans, and "
            "preferences. Shared food and nutrition reference data is kept."
        )
        danger_description.setObjectName("dangerZoneDescription")
        danger_description.setWordWrap(True)

        self.delete_account_button = QPushButton("Delete Account")
        self.delete_account_button.setObjectName("dangerButton")
        self.delete_account_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.delete_account_button.setEnabled(
            self.authentication_service is not None
        )
        self.delete_account_button.clicked.connect(
            self.delete_account
        )

        danger_layout.addWidget(danger_heading)
        danger_layout.addWidget(danger_description)
        danger_layout.addWidget(
            self.delete_account_button,
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        main_layout.addWidget(danger_zone)

        main_layout.addStretch()

        self.apply_styles()

    @staticmethod
    def create_value_label():

        label = QLabel("--")
        label.setObjectName("profile_value")
        label.setWordWrap(True)

        return label

    @staticmethod
    def create_profile_info_item(title, value_label):
        item = QFrame()
        item.setObjectName("profileInfoItem")
        layout = QVBoxLayout(item)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(4)
        title_label = QLabel(title)
        title_label.setObjectName("mutedText")
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        return item

    @staticmethod
    def add_profile_row(layout, title, value_label):

        row = QHBoxLayout()
        row.setSpacing(20)

        title_label = QLabel(title)
        title_label.setObjectName("field_label")
        title_label.setMinimumWidth(150)

        row.addWidget(title_label)
        row.addWidget(value_label, 1)

        layout.addLayout(row)

    # --------------------------------------------------
    # PROFILE OPERATIONS
    # --------------------------------------------------

    def load_profile(self):

        try:

            self.user_id = (
                self.session_manager.get_current_user_id()
            )

            if self.user_id is None:
                raise RuntimeError(
                    "Your session has expired. Please log in again."
                )

            self.profile = self.profile_service.get_profile(
                self.user_id
            )

            if self.profile is None:
                self.show_error(
                    "Your nutrition profile could not be found."
                )
                self.edit_button.setEnabled(False)
                return

            self.display_profile()

        except Exception as error:

            self.show_error(
                f"Could not load your profile:\n{error}"
            )

    def display_profile(self):

        name = str(self.profile["name"])
        self.overview_name.setText(name)
        initials = "".join(part[0] for part in name.split() if part)[:2]
        self.avatar_label.setText(initials.upper() or "U")

        self.name_label.setText(
            name
        )

        self.age_label.setText(
            f'{self.profile["age"]} years'
        )

        self.sex_label.setText(
            self.profile["sex"].title()
        )

        # Display height in feet and inches.
        total_inches = round(
            float(self.profile["height_cm"]) / 2.54
        )

        feet, inches = divmod(total_inches, 12)

        self.height_label.setText(
            f"{feet} ft {inches} in"
        )

        self.weight_label.setText(
            f'{self.profile["weight_kg"]:.1f} kg'
        )

        self.activity_label.setText(
            self.profile["activity_level"]
            .replace("_", " ")
            .title()
        )

        self.goal_label.setText(
            self.profile["goal"]
            .replace("_", " ")
            .title()
        )
        try:
            preferences = self.preference_service.get_user_preferences(
                self.user_id
            )
            values = [
                str(item.get("preference_value", "")).replace("_", " ").title()
                for item in preferences
                if item.get("preference_value")
            ]
            self.preferences_label.setText(
                ", ".join(values) if values else "No dietary preferences recorded"
            )
        except Exception:
            self.preferences_label.setText("Dietary preferences unavailable")

    def edit_profile(self):

        if self.profile is None:
            return

        dialog = ProfileDialog(
            parent=self,
            profile=self.profile,
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        updates = dialog.get_profile_data()

        try:

            updated = self.profile_service.update_profile(
                self.user_id,
                **updates,
            )

            if updated:

                self.load_profile()

                NotificationDialog.success(
                    self,
                    "Profile Updated",
                    "Your nutrition profile was updated successfully.",
                )

            else:

                self.show_error(
                    "Your profile could not be updated."
                )

        except (ValueError, PermissionError, RuntimeError) as error:

            self.show_error(str(error))

        except Exception as error:

            self.show_error(
                f"Profile update failed:\n{error}"
            )

    def delete_account(self):
        if self.authentication_service is None:
            self.show_error(
                "Account deletion is unavailable. Please restart the application."
            )
            return

        dialog = DeleteAccountDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        password = dialog.password_input.text()
        dialog.password_input.clear()
        try:
            deleted = self.authentication_service.delete_account(
                self.user_id,
                password,
            )
        except Exception as error:
            NotificationDialog.error(
                self,
                "Account Not Deleted",
                f"Your account and its data were not deleted.\n\n{error}",
            )
            return
        finally:
            password = None

        if not deleted:
            NotificationDialog.error(
                self,
                "Account Not Deleted",
                "The account deletion service did not complete the request.",
            )
            return

        NotificationDialog.success(
            self,
            "Account Deleted",
            "Your account and associated records have been permanently deleted.",
        )
        self.account_deleted.emit()

    # --------------------------------------------------
    # STYLING
    # --------------------------------------------------

    def apply_styles(self):

        apply_theme(self)

    # --------------------------------------------------
    # MESSAGE HELPERS
    # --------------------------------------------------

    def show_error(self, message):

        NotificationDialog.error(
            self,
            "My Profile",
            message,
        )


class DeleteAccountDialog(QDialog):
    """Confirms permanent deletion and collects the current password."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Delete Account")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        heading = QLabel("Permanently delete your account?")
        heading.setObjectName("dangerZoneTitle")
        explanation = QLabel(
            "This action permanently deletes your profile and associated "
            "account records, including meal logs, saved plans, and "
            "preferences. Shared food and nutrition reference data is not deleted."
        )
        explanation.setWordWrap(True)
        explanation.setObjectName("dangerZoneDescription")

        self.confirm_checkbox = QCheckBox(
            "I understand this account deletion is permanent."
        )
        self.password_input = QLineEdit()
        self.password_input.setObjectName("deleteAccountPassword")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Current password")
        self.password_input.setAccessibleName("Current password")

        layout.addWidget(heading)
        layout.addWidget(explanation)
        layout.addWidget(self.confirm_checkbox)
        layout.addWidget(self.password_input)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Ok
        )
        self.delete_button = self.buttons.button(
            QDialogButtonBox.StandardButton.Ok
        )
        self.delete_button.setText("Delete Account")
        self.delete_button.setObjectName("dangerButton")
        self.delete_button.setEnabled(False)
        self.buttons.button(
            QDialogButtonBox.StandardButton.Cancel
        ).setText("Cancel")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self.confirm_checkbox.toggled.connect(self._update_delete_enabled)
        self.password_input.textChanged.connect(self._update_delete_enabled)

    def _update_delete_enabled(self):
        self.delete_button.setEnabled(
            self.confirm_checkbox.isChecked()
            and bool(self.password_input.text())
        )
