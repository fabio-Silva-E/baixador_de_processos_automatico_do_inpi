from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest
from PyQt5.QtWidgets import QApplication, QDialog, QLabel

from core import licenca
from ui import licenca_ui


@pytest.fixture
def trial_state(tmp_path, monkeypatch):
    monkeypatch.setattr(licenca, "OPENINGS_FILE", tmp_path / "aberturas.dat")
    monkeypatch.setattr(licenca, "LICENSE_FILE", tmp_path / "sys.dat")
    monkeypatch.setattr(licenca, "get_machine_id", lambda: "test-machine")
    return tmp_path


@pytest.fixture(scope="module")
def qt_application():
    application = QApplication.instance() or QApplication([])
    yield application


def test_counter_increments_and_persists(trial_state):
    assert [licenca.register_opening() for _ in range(4)] == [1, 2, 3, 4]
    assert licenca.load_openings() == 4


def test_invalid_counter_restarts_from_zero(trial_state):
    licenca.OPENINGS_FILE.write_text("invalid content", encoding="utf-8")

    assert licenca.load_openings() == 0
    assert licenca.register_opening() == 1


def test_four_openings_allowed_and_fifth_requests_key(trial_state, monkeypatch):
    dialog = MagicMock()
    dialog.exec_.return_value = QDialog.Rejected
    factory = MagicMock(return_value=dialog)
    monkeypatch.setattr(licenca_ui, "LicenseWindow", factory)

    assert all(licenca_ui.check_or_request_license() for _ in range(4))
    factory.assert_not_called()

    assert not licenca_ui.check_or_request_license()
    factory.assert_called_once_with(limit_reached=True)
    assert licenca.load_openings() == 5


def test_valid_license_unlocks_openings_without_requesting_key(trial_state, monkeypatch):
    expiry_date = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
    licenca.save_license(licenca.generate_license("test-machine", expiry_date))
    factory = MagicMock()
    monkeypatch.setattr(licenca_ui, "LicenseWindow", factory)

    assert all(licenca_ui.check_or_request_license() for _ in range(6))
    factory.assert_not_called()


def test_key_activated_on_fifth_opening_unlocks_subsequent_openings(
    trial_state, monkeypatch
):
    expiry_date = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
    key = licenca.generate_license("test-machine", expiry_date)
    licenca.OPENINGS_FILE.write_text("4", encoding="utf-8")

    def activate():
        licenca.save_license(key)
        return QDialog.Accepted

    dialog = MagicMock()
    dialog.exec_.side_effect = activate
    factory = MagicMock(return_value=dialog)
    monkeypatch.setattr(licenca_ui, "LicenseWindow", factory)

    assert licenca_ui.check_or_request_license()
    assert licenca.load_license() == key
    assert licenca_ui.check_or_request_license()
    factory.assert_called_once_with(limit_reached=True)


def test_expired_license_does_not_unlock_trial(trial_state, monkeypatch):
    expiry_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    licenca.save_license(licenca.generate_license("test-machine", expiry_date))
    dialog = MagicMock()
    dialog.exec_.return_value = QDialog.Rejected
    monkeypatch.setattr(licenca_ui, "LicenseWindow", MagicMock(return_value=dialog))

    assert all(licenca_ui.check_or_request_license() for _ in range(4))
    assert not licenca_ui.check_or_request_license()


def test_window_explains_four_opening_limit(qt_application, monkeypatch):
    monkeypatch.setattr(licenca_ui, "get_machine_id", lambda: "test-machine")
    window = licenca_ui.LicenseWindow(limit_reached=True)
    texts = [field.text() for field in window.findChildren(QLabel)]

    assert any("four trial openings" in text for text in texts)
    window.close()
