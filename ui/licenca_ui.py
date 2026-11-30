from PyQt5.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QMessageBox,
    QApplication,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from core.licenca import (
    get_machine_id,
    validate_license,
    save_license,
    is_license_valid,
    register_opening,
    TRIAL_OPENINGS_LIMIT,
)


class LicenseWindow(QDialog):

    def __init__(self, parent=None, limit_reached=False):
        super().__init__(parent)
        self.limit_reached = limit_reached
        self.setWindowTitle("Activation — INPI Busca")
        self.setFixedSize(480, 320 if limit_reached else 280)
        self.setWindowFlags(Qt.Dialog | Qt.WindowTitleHint | Qt.CustomizeWindowHint)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 24, 24, 24)

        title = QLabel("🔐 Activation required")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        if self.limit_reached:
            warning = QLabel(
                "The four trial openings have been used.\n"
                "Enter a valid license key to continue."
            )
            warning.setAlignment(Qt.AlignCenter)
            warning.setWordWrap(True)
            layout.addWidget(warning)

        layout.addWidget(QLabel("Your machine ID (send it to the developer):"))
        machine_id = get_machine_id()
        row_id = QHBoxLayout()
        self.entry_id = QLineEdit(machine_id)
        self.entry_id.setReadOnly(True)
        row_id.addWidget(self.entry_id)
        btn_copy = QPushButton("Copy")
        btn_copy.setFixedWidth(70)
        btn_copy.clicked.connect(self._copy_id)
        row_id.addWidget(btn_copy)
        layout.addLayout(row_id)

        layout.addWidget(QLabel("Paste your license below:"))
        self.license_entry = QLineEdit()
        self.license_entry.setPlaceholderText("xxxx|yyyy-mm-dd|zzzz")
        layout.addWidget(self.license_entry)

        row_btn = QHBoxLayout()
        btn_activate = QPushButton("✅ Activate")
        btn_activate.setFixedHeight(36)
        btn_activate.setStyleSheet(
            "background-color: #2ecc71; color: white; font-weight: bold;"
        )
        btn_activate.clicked.connect(self._activate)
        row_btn.addWidget(btn_activate)

        btn_exit = QPushButton("❌ Exit")
        btn_exit.setFixedHeight(36)
        btn_exit.clicked.connect(self.reject)
        row_btn.addWidget(btn_exit)
        layout.addLayout(row_btn)

    def _copy_id(self):
        QApplication.clipboard().setText(self.entry_id.text())
        QMessageBox.information(
            self, "Copied", "ID copied to the clipboard!"
        )

    def _activate(self):
        license_key = self.license_entry.text().strip()
        if validate_license(license_key):
            save_license(license_key)
            QMessageBox.information(self, "Success", "✅ License activated successfully!")
            self.accept()
        else:
            QMessageBox.critical(
                self,
                "Error",
                "❌ Invalid or expired license.\n"
                "Check the key and try again.",
            )


def check_or_request_license() -> bool:
    openings = register_opening()
    if is_license_valid() or openings <= TRIAL_OPENINGS_LIMIT:
        return True

    window = LicenseWindow(limit_reached=True)
    result = window.exec_()
    return result == QDialog.Accepted and is_license_valid()
