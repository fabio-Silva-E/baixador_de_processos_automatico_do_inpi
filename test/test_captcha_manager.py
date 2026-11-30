from unittest.mock import MagicMock
from core.captcha_manager import detect_worker_with_captcha, click_solver_button


def test_detect_worker_by_modal():

    manager = MagicMock()

    manager._driver_locks = {
        1: MagicMock(),
        2: MagicMock(),
        3: MagicMock(),
        4: MagicMock()
    }

    modal = MagicMock()
    modal.is_displayed.return_value = True

    driver = MagicMock()
    driver.find_element.return_value = modal

    manager.driver1 = driver
    manager.driver2 = None
    manager.driver3 = None

    worker = detect_worker_with_captcha(manager)

    assert worker == 1


def test_detect_worker_by_recaptcha():

    manager = MagicMock()

    manager._driver_locks = {
        1: MagicMock(),
        2: MagicMock(),
        3: MagicMock(),
        4: MagicMock()
    }

    driver = MagicMock()

    driver.find_element.side_effect = [
        Exception(),
        MagicMock()
    ]

    manager.driver1 = driver

    worker = detect_worker_with_captcha(manager)

    assert worker == 1
def test_detect_worker_without_captcha():

    manager = MagicMock()

    manager._driver_locks = {
        1: MagicMock(),
        2: MagicMock(),
        3: MagicMock(),
        4: MagicMock()
    }

    driver = MagicMock()
    driver.find_element.side_effect = Exception()

    manager.driver1 = driver
    manager.driver2 = driver
    manager.driver3 = driver
    manager.driver4 = driver

    assert detect_worker_with_captcha(manager) is None

import time

from core.captcha_manager import is_captcha_stuck


def test_captcha_stuck_true():

    manager = MagicMock()

    manager.captcha_start_time = {
        1: time.time() - 20
    }

    assert is_captcha_stuck(
        manager,
        1,
        limit=10
    )

def test_captcha_stuck_false():

    manager = MagicMock()

    manager.captcha_start_time = {
        1: time.time()
    }

    assert not is_captcha_stuck(
        manager,
        1,
        limit=10
    )


def test_captcha_stuck_without_worker():

    manager = MagicMock()

    manager.captcha_start_time = {}

    assert not is_captcha_stuck(
        manager,
        1
    )

from unittest.mock import MagicMock

from core.captcha_manager import (
    selenium_get_recaptcha_iframe
)


def test_iframe_by_src():

    iframe = MagicMock()

    iframe.get_attribute.side_effect = (
        lambda name:
        "https://google.com/api2/anchor"
        if name == "src"
        else ""
    )

    driver = MagicMock()

    driver.find_elements.return_value = [
        iframe
    ]

    result = selenium_get_recaptcha_iframe(
        MagicMock(),
        driver
    )

    assert result == iframe

def test_iframe_by_title():

    iframe = MagicMock()

    def attrs(name):

        if name == "src":
            return ""

        if name == "title":
            return "reCAPTCHA"

        return ""

    iframe.get_attribute.side_effect = attrs

    driver = MagicMock()

    driver.find_elements.return_value = [
        iframe
    ]

    result = selenium_get_recaptcha_iframe(
        MagicMock(),
        driver
    )

    assert result == iframe

def test_iframe_not_found():

    iframe = MagicMock()

    iframe.get_attribute.return_value = ""

    driver = MagicMock()

    driver.find_elements.return_value = [
        iframe
    ]

    result = selenium_get_recaptcha_iframe(
        MagicMock(),
        driver
    )

    assert result is None

from unittest.mock import MagicMock, patch

from core.captcha_manager import click_reload_twice


@patch("core.captcha_manager.WebDriverWait")
def test_reload_found(wait_mock):
    manager = MagicMock()
    driver = MagicMock()
    iframe = MagicMock()
    iframe.get_attribute.return_value = "https://www.google.com/api2/bframe/"
    driver.find_elements.return_value = [iframe]
    button = MagicMock()
    wait_mock.return_value.until.return_value = button

    assert click_reload_twice(manager, driver, 1)
    driver.switch_to.frame.assert_called_once_with(iframe)
    assert driver.execute_script.call_count == 2
    driver.switch_to.default_content.assert_called_once_with()


def test_reload_without_iframe():
    manager = MagicMock()
    driver = MagicMock()
    driver.find_elements.return_value = []

    assert not click_reload_twice(manager, driver, 1)

def test_solver_button_success():
    manager = MagicMock()
    box = MagicMock()
    pos = MagicMock(x=10, y=20)

    with (
        patch(
            "core.captcha_manager.pyautogui.locateAllOnScreen",
            return_value=[box],
        ),
        patch("core.captcha_manager.pyautogui.center", return_value=pos),
        patch("core.captcha_manager.safe_click", return_value=True),
        patch("core.captcha_manager.pyautogui.moveTo") as move,
        patch("core.captcha_manager.pyautogui.click") as click,
    ):
        assert click_solver_button(manager)

    move.assert_called_once_with(10, 20, duration=0.3)
    click.assert_called_once_with()


def test_solver_button_not_found():
    manager = MagicMock()

    with (
        patch(
            "core.captcha_manager.pyautogui.locateAllOnScreen",
            return_value=[],
        ),
        patch("core.captcha_manager.pyautogui.click") as click,
    ):
        assert not click_solver_button(manager)

    click.assert_not_called()
