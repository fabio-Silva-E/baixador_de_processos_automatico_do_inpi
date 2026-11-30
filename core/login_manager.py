import threading
import time

from selenium.common import TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait

from config.settings import (
    WAIT_MEDIUM,
    WAIT_POPUP,
    WAIT_FACTOR,
    DELAY_SCREEN,
    DELAY_ACTION,
    DELAY_POPUP,
    pause,
)


_RESTART_LOCKS = {w: threading.Lock() for w in (1, 2, 3, 4)}
_RESTART_FAILURES = {w: 0 for w in (1, 2, 3, 4)}
_BASE_RESTART_DELAY_S = 5
_MAX_RESTART_DELAY_S = 120


def login_three_tabs(self):
    self.login_inpi(self.driver1, self.user_input, self.password_input)
    self.ensure_login(self.driver1)

    self.login_inpi(self.driver2, self.user_input_2, self.password_input_2)
    self.ensure_login(self.driver2)

    self.login_inpi(self.driver3, self.user_input_3, self.password_input_3)
    self.ensure_login(self.driver3)

    self.log_new("✅ Login completed in all three browsers")




def login_inpi(self, driver, user_input, password_input):
    driver.get("https://busca.inpi.gov.br/pePI/")

    login_field = WebDriverWait(driver, 30 * WAIT_FACTOR).until(
        EC.presence_of_element_located((By.NAME, "T_Login"))
    )
    pause(DELAY_SCREEN)
    login_field.clear()
    login_field.send_keys(user_input.text())
    pause(DELAY_ACTION)

    password_field = WebDriverWait(driver, 15 * WAIT_FACTOR).until(
        EC.presence_of_element_located((By.NAME, "T_Senha"))
    )
    password_field.clear()
    password_field.send_keys(password_input.text())
    pause(DELAY_ACTION)

    WebDriverWait(driver, 15 * WAIT_FACTOR).until(
        EC.element_to_be_clickable(
            (By.XPATH, "//input[@type='submit' and contains(@value,'Continuar')]")
        )
    ).click()


def ensure_login(self, driver):
    self.log_new("LOGIN 1")
    self.log_new("ENSURE LOGIN START")

    self.log_new(driver)

    self.log_new(driver.session_id)

    self.log_new("BEFORE FIND_ELEMENT")
    try:
        self.log_new("LOGIN 2")
        driver.find_element(By.NAME, "NumPedido")
        self.log_new("FINDELEMENT OK")
        self.log_new("✅ User is already logged in and on the correct page.")
        return
    except:
        pass
    self.log_new("🔐 User is not on the correct page. Ensuring login...")
    try:
        worker_id = self._worker_id_by_driver(driver)
        if worker_id is None:
            raise Exception("Driver does not match any active worker")
        self.login_inpi(
            driver, self._current_user(worker_id), self._current_password(worker_id)
        )
        self.log_new("LOGIN 3")
    except Exception as e:
        raise Exception(f"Login failed: {e}")
    WebDriverWait(driver, WAIT_MEDIUM).until(
        EC.presence_of_element_located((By.TAG_NAME, "body"))
    )
    pause(DELAY_SCREEN)
    self.log_new("🔑 Login completed. Accessing Brands menu...")
    try:
        brands_menu = WebDriverWait(driver, WAIT_MEDIUM).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "area[href*='Pesquisa_num_processo.jsp']")
            )
        )
        pause(DELAY_ACTION)
        driver.execute_script("arguments[0].click();", brands_menu)
    except TimeoutException:
        raise Exception("❌ Could not locate the Brands menu")
    try:
        WebDriverWait(driver, WAIT_MEDIUM).until(
            EC.presence_of_element_located((By.NAME, "NumPedido"))
        )
        self.log_new("✅ Process search page loaded successfully.")
        pause(DELAY_SCREEN)
    except TimeoutException:
        raise Exception("❌ NumPedido field did not appear after accessing Brands")


def _restart_worker_session_impl(self, worker_id):

    from core.selenium_controller import SeleniumController

    self.log_new(f"⚠️ ♻️ Worker {worker_id}: restarting browser session...")

    try:
        old_selenium = self._selenium_by_worker(worker_id)
        old_selenium.stop()
    except Exception as e:
        self.log_new(f"⚠️ Worker {worker_id}: error stopping old session: {e}")

    time.sleep(2)

    new_selenium = SeleniumController()
    new_selenium.worker_id = worker_id
    new_driver = new_selenium.start()
    try:
        new_driver.get("https://busca.inpi.gov.br/pePI/")
    except Exception:
        new_selenium.stop()
        raise

    if worker_id == 1:
        self.selenium1 = new_selenium
        self.driver1 = new_driver
    elif worker_id == 2:
        self.selenium2 = new_selenium
        self.driver2 = new_driver
    elif worker_id == 3:
        self.selenium3 = new_selenium
        self.driver3 = new_driver
    elif worker_id == 4:
        self.selenium4 = new_selenium
        self.driver4 = new_driver

    try:
        if getattr(self, "_tab_monitor_enabled", True):
            new_selenium.tab_monitor_active = True
            new_selenium.start_tab_monitor()
    except Exception:
        pass

    self.log_new(f"⚠️ Worker {worker_id}: session restarted successfully")


def restart_worker_session(self, worker_id):

    lock = _RESTART_LOCKS.setdefault(worker_id, threading.Lock())
    if not lock.acquire(blocking=False):
        self.log_new(
            f"⚠️ Worker {worker_id}: session restart already in progress — request ignored"
        )
        return

    try:
        failures = _RESTART_FAILURES.get(worker_id, 0)
        if failures:
            pause_seconds = min(
                _BASE_RESTART_DELAY_S * (2 ** (failures - 1)), _MAX_RESTART_DELAY_S
            )
            self.log_new(
                f"⚠️ Worker {worker_id}: {failures} consecutive restart attempt(s) failed — "
                f"waiting {pause_seconds}s before trying again"
            )
            time.sleep(pause_seconds)

        try:
            _restart_worker_session_impl(self, worker_id)
        except Exception:
            _RESTART_FAILURES[worker_id] = failures + 1
            raise
        _RESTART_FAILURES[worker_id] = 0
    finally:
        lock.release()


def ensure_petition_access(self, driver):

    self.log_new("🔍 Checking whether broad petition access is needed...")

    try:
        broad_access_link = WebDriverWait(driver, WAIT_MEDIUM).until(
            EC.presence_of_element_located(
                (
                    By.XPATH,
                    "//a[contains(normalize-space(),'Clique aqui para ter acesso as petições')]",
                )
            )
        )
    except TimeoutException:
        self.log_new("🔓 No petition restriction detected")
        return False

    self.log_new("🔐 Restricted access detected. Requesting release...")

    try:
        driver.execute_script("arguments[0].scrollIntoView(true);", broad_access_link)
        pause(0.5)
        pause(DELAY_ACTION)
        broad_access_link.click()
        self.log_new("🪟 Broad-access link clicked — popup should open")
    except Exception as e:
        self.log_new(f"❌ Error clicking the broad-access link: {e}")
        raise

    return True


def release_petition_access(self, driver):
    main_window = driver.current_window_handle

    try:
        worker_id = self._worker_id_by_driver(driver)
        selenium_ctrl = self._selenium_by_worker(worker_id) if worker_id else None
        if selenium_ctrl:
            selenium_ctrl.block_tab_closing = True
    except Exception:
        selenium_ctrl = None

    try:
        self.log_new("🔍 Checking broad-access popup...")

        def _is_popup_valid(d):
            for h in d.window_handles:
                if h == main_window:
                    continue
                try:
                    d.switch_to.window(h)
                    if "Finalidade do Acesso" in d.title:
                        return h
                except Exception:
                    continue
            return None

        popup_window = WebDriverWait(driver, WAIT_POPUP).until(
            lambda d: _is_popup_valid(d)
        )
        driver.switch_to.window(popup_window)
        self.log_new("🪟 Broad-access popup detected")
        checkbox = WebDriverWait(driver, WAIT_POPUP).until(
            EC.element_to_be_clickable((By.ID, "aceite"))
        )
        pause(DELAY_POPUP)
        driver.execute_script("arguments[0].click();", checkbox)
        self.log_new("☑️ Agreement checkbox checked")
        submit_button = WebDriverWait(driver, WAIT_POPUP).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//input[@type='submit' and @name='Enviar']")
            )
        )
        pause(DELAY_POPUP)
        driver.execute_script("arguments[0].click();", submit_button)
        self.log_new("📨 Form submitted")
        WebDriverWait(driver, WAIT_POPUP).until(lambda d: len(d.window_handles) == 1)
        driver.switch_to.window(main_window)
        pause(DELAY_POPUP)
        self.log_new("✅ Petition access released successfully")
    except TimeoutException:
        self.log_new("🔓 No broad-access popup detected")
        for window in list(driver.window_handles):
            if window != main_window:
                try:
                    driver.switch_to.window(window)
                    driver.close()
                except Exception:
                    pass
        driver.switch_to.window(main_window)

        raise Exception("Broad-access popup could not be released (timeout)")

    finally:
        if selenium_ctrl is not None:
            selenium_ctrl.block_tab_closing = False
