import pyautogui

import time


import requests
import threading

from config.settings import (
    WAIT_MEDIUM,
    WAIT_SHORT,
    WAIT_LONG,
    DELAY_CAPTCHA,
    DELAY_ACTION,
    pause,
)


from config.paths import BASE_DIR

from pathlib import Path
from selenium.webdriver.common.by import By
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
    ElementClickInterceptedException,
    UnexpectedAlertPresentException,
    NoAlertPresentException,
)
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

import ctypes
from ctypes import wintypes

_user32 = ctypes.windll.user32
_user32.WindowFromPoint.argtypes = [wintypes.POINT]
_user32.WindowFromPoint.restype = wintypes.HWND
_user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetAncestor.restype = wintypes.HWND
_user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.GetClassNameW.restype = ctypes.c_int


def safe_click(x, y):

    try:
        hwnd = _user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
        if not hwnd:
            return False
        root = _user32.GetAncestor(hwnd, 2) or hwnd
        name = ctypes.create_unicode_buffer(256)
        _user32.GetClassNameW(root, name, 256)
        return name.value == "Chrome_WidgetWin_1"
    except Exception:
        return False


import pyautogui


def start_captcha_monitor(self):

    return

    if getattr(self, "_captcha_monitor_active", False):
        return

    self._captcha_monitor_active = True

    threading.Thread(target=self._captcha_monitor_loop, daemon=True).start()


def _captcha_monitor_loop(self):

    while self._captcha_monitor_active:

        for worker_id in (1, 2, 3, 4):

            driver = getattr(self, f"driver{worker_id}", None)

            if not driver:
                continue

            try:

                modal = driver.find_element(By.ID, "janelaModalCaptchaDownload")

                if modal.is_displayed():

                    self.log_new(f"🧩 Captcha active on worker {worker_id}")

            except:
                pass

        time.sleep(5)


def start_auto_solver(self):
    if getattr(self, "_solver_active", False):
        return

    self._solver_active = True

    self._solver_thread = threading.Thread(target=self._solver_button_loop, daemon=True)
    self._solver_thread.start()


def detect_worker_with_captcha(self):
    for wid in (1, 2, 3, 4):
        lock = self._driver_locks[wid]
        driver = getattr(self, f"driver{wid}", None)

        if not driver:
            continue

        with lock:
            try:
                modal = driver.find_element(By.ID, "janelaModalCaptchaDownload")
                if modal.is_displayed():
                    return wid
            except:
                pass

            try:
                driver.find_element(By.CSS_SELECTOR, ".g-recaptcha")
                return wid
            except:
                pass

    return None


def _solver_button_loop(self):
    self._last_solver_click = 0

    while self._solver_active:

        try:
            if not any(self.captcha_state.values()):
                time.sleep(1)
                continue

            now = time.time()

            if now - self._last_solver_click > 1:
                if self.click_solver_button():
                    self._last_solver_click = now

            if self.click_try_again():
                self.log_new("🔄 Try Again clicked")

        except Exception as e:
            print(f"⚠️ Solver loop error: {e}")

        time.sleep(2)


def stop_auto_solver(self):
    self._solver_active = False
    self.log_new("🛑 Automatic solver stopped")


def click_solver_button(self):
    img_path = BASE_DIR / "assets" / "solver_button.png"

    if not img_path.exists():
        self.log_new("❌ solver_button.png not found")
        return False

    try:
        target = None
        for box in pyautogui.locateAllOnScreen(str(img_path), confidence=0.78):
            center = pyautogui.center(box)
            if safe_click(center.x, center.y):
                target = center
                break

        if target:
            pyautogui.moveTo(target.x, target.y, duration=0.3)
            pyautogui.click()
            self.log_new("🤖 Solver button clicked via PyAutoGUI")
            return True
        return False

    except Exception as e:
        if str(e) and "Could not locate" not in str(e):
            self.log_new(f"⚠️ Error locating/clicking solver_button: {e}")
        return False


def click_try_again(self, confidence=0.8):

    modal_path = BASE_DIR / "assets" / "modal_try_again.png"
    button_path = BASE_DIR / "assets" / "botao_try_again.png"

    if not modal_path.exists() or not button_path.exists():
        return False

    try:

        modal = pyautogui.locateOnScreen(str(modal_path), confidence=confidence)

        if not modal:
            return False

        button = pyautogui.locateCenterOnScreen(
            str(button_path), confidence=confidence, region=modal
        )

        if button:

            if not safe_click(button.x, button.y):
                return False

            pyautogui.moveTo(button.x, button.y, duration=0.2)
            pyautogui.click()

            self.log("🔄 Try Again button clicked!")

            for wid in (1, 2, 3, 4):
                self.captcha_retry[wid] = True

            return True

        return False

    except Exception as e:
        if str(e) and "Could not locate" not in str(e):
            self.log_new(f"⚠️ Error locating/clicking try_again: {e}")
        return False


def handle_captcha_modal(self, driver, worker_id):

    if self.captcha_state.get(worker_id, False):
        self.log(f"[W{worker_id}] ⛔ captcha_state=True — waiting for release...")
        wait_start_time = time.time()
        while self.captcha_state.get(worker_id, False) and time.time() - wait_start_time < 5:
            time.sleep(0.2)
        if self.captcha_state.get(worker_id, False):
            self.log(f"[W{worker_id}] ❌ not released within 5s — aborting")
            return None
        self.log(f"[W{worker_id}] ✅ released — continuing")

    self.captcha_state[worker_id] = True
    if not hasattr(self, "captcha_start_time"):
        self.captcha_start_time = {}
    if not hasattr(self, "captcha_reload_count"):
        self.captcha_reload_count = {}

    self.captcha_start_time[worker_id] = time.time()

    try:
        self.log(f"[W{worker_id}] 🧩 waiting for modal... WAIT_LONG={WAIT_LONG}s")
        t0 = time.time()
        modal = None
        while time.time() - t0 < WAIT_LONG:
            try:
                modal = driver.find_element(
                    By.CSS_SELECTOR, "#janelaModalCaptchaDownload"
                )
                if modal.is_displayed():
                    self.log(
                        f"[W{worker_id}] ✅ modal visible t={time.time() - t0:.1f}s"
                    )
                    break
            except NoSuchElementException:
                try:
                    g = driver.find_element(By.CSS_SELECTOR, ".g-recaptcha")
                    if g.is_displayed():
                        self.log(f"[W{worker_id}] ✅ g-recaptcha visible")
                        break
                except NoSuchElementException:
                    pass
            except Exception as e:
                self.log(
                    f"[W{worker_id}] ❌ MODAL LOOP ERROR: {type(e).__name__}: {e}"
                )
                break
            self.log(
                f"[W{worker_id}] loop t={time.time() - t0:.1f}s waiting for modal..."
            )
            time.sleep(1)

        if modal:
            self.log("[captcha] modal visible")
        else:
            self.log(
                "[captcha] modal not found explicitly — trying to detect .g-recaptcha"
            )

        pause(DELAY_CAPTCHA)
        iframe = self.selenium_get_recaptcha_iframe(driver)
        self.log(
            f"[W{worker_id}] iframe={'found' if iframe else 'not found'}"
        )

        if iframe:
            try:
                driver.switch_to.frame(iframe)
                try:
                    checkbox = WebDriverWait(driver, WAIT_SHORT).until(
                        EC.element_to_be_clickable((By.ID, "recaptcha-anchor"))
                    )
                    pause(DELAY_ACTION)
                    checkbox.click()
                    self.log_new("[captcha] checkbox clicked")
                    pause(DELAY_CAPTCHA)
                except Exception:
                    self.log_new("[captcha] failed to click checkbox")
                finally:
                    driver.switch_to.default_content()
            except Exception:
                self.log_new("[captcha] switch_to.frame error")
        else:
            self.log_new("[captcha] reCAPTCHA iframe not found")

        token = None
        timeout = self.get_timeout()
        start_time = time.time()

        while time.time() - start_time < timeout:

            try:
                token_input = driver.find_element(By.ID, "recaptcha-token")
                val = token_input.get_attribute("value")
                if val and len(val) > 10:
                    token = val
                    break
            except NoSuchElementException:
                pass
            try:
                gr = driver.find_element(
                    By.CSS_SELECTOR, "textarea.g-recaptcha-response"
                )
                val2 = gr.get_attribute("value")
                if val2 and len(val2) > 10:
                    token = val2
                    break
            except NoSuchElementException:
                pass
            except Exception:
                pass

            if self.captcha_retry.get(worker_id):
                self.log(f"🔄 Restarting captcha on worker {worker_id}")
                self.captcha_retry[worker_id] = False
                self.captcha_state[worker_id] = False
                return self.handle_captcha_modal(driver, worker_id)

            if self.is_session_expired(driver):
                self.log(f"[W{worker_id}] ⚠️ session expired in token loop — aborting")
                try:
                    self.ensure_login(driver)
                    self.log(f"[W{worker_id}] ✅ logged in again")
                except Exception as e:
                    self.log(f"[W{worker_id}] ❌ login retry failed:")
                return None

            if self.is_captcha_stuck(worker_id):
                self.log(f"🔥 ENTERED STUCK CAPTCHA W{worker_id}")
                self.captcha_reload_count[worker_id] = (
                    self.captcha_reload_count.get(worker_id, 0) + 1
                )

                while self.is_captcha_stuck(worker_id):
                    try:
                        token_input = driver.find_element(By.ID, "recaptcha-token")
                        val = token_input.get_attribute("value")
                        if val and len(val) > 10:
                            token = val
                            self.log(
                                f"[W{worker_id}] ✅ token detected before reload — exiting"
                            )
                            break
                    except NoSuchElementException:
                        pass
                    try:
                        gr = driver.find_element(
                            By.CSS_SELECTOR, "textarea.g-recaptcha-response"
                        )
                        val2 = gr.get_attribute("value")
                        if val2 and len(val2) > 10:
                            token = val2
                            self.log(
                                f"[W{worker_id}] ✅ token detected before reload — exiting"
                            )
                            break
                    except NoSuchElementException:
                        pass

                    if token:
                        break

                    if self.is_session_expired(driver):
                        self.log(
                            f"[W{worker_id}] ⚠️ session expired during reload — aborting"
                        )
                        try:
                            self.ensure_login(driver)
                        except Exception:
                            pass
                        return None
                    ok = self.click_reload_twice(driver, worker_id)
                    self.log(f"🔥 Reload clicked ok={ok} — waiting 3s...")
                    self.captcha_start_time[worker_id] = time.time()
                    time.sleep(self.get_reload_interval())
                    if self.captcha_retry.get(worker_id) or not self.captcha_state.get(
                        worker_id, False
                    ):
                        break

                self.captcha_start_time[worker_id] = time.time()
                continue

            time.sleep(1)

        if token:
            self.log(f"[captcha] token detected (len={len(token)})")
            try:
                script_set = """
                (function(t){
                    var ga = document.querySelector('textarea.g-recaptcha-response');
                    if(ga){ ga.value = t; ga.style.display='block'; }
                    var ri = document.getElementById('recaptcha-token');
                    if(ri) ri.value = t;
                    return true;
                })(arguments[0]);
                """
                driver.execute_script(script_set, token)
            except Exception:
                self.log_new("Error injecting token through JS")

            pause(DELAY_CAPTCHA)

            pdf_path = self.wait_for_download_button(driver, worker_id)
            return pdf_path

        else:
            self.log(f"[W{worker_id}] ❌ token not detected — timeout={timeout}s")
            return None

    except Exception as e:
        import traceback

        self.log(
            f"[W{worker_id}] 💥 GENERAL CAPTCHA ERROR: {type(e).__name__}: {e}\n{traceback.format_exc()}"
        )
        return None

    finally:
        self.captcha_state[worker_id] = False
        if hasattr(self, "captcha_start_time"):
            self.captcha_start_time.pop(worker_id, None)
        self.log(f"[W{worker_id}] finally executed")


def selenium_get_recaptcha_iframe(self, driver):
    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        for fr in iframes:
            src = fr.get_attribute("src") or ""
            if "api2/anchor" in src or "recaptcha" in src and "anchor" in src:
                return fr
        for fr in iframes:
            title = fr.get_attribute("title") or ""
            if "reCAPTCHA" in title or "recaptcha" in title.lower():
                return fr
    except Exception:
        pass
    return None


def click_image(self, timeout=15, confidence=0.85, click=True, delay=0.5):
    path = BASE_DIR / "assets" / "solver_button.png"
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")
    start_time = time.time()
    while time.time() - start_time < timeout:
        pos = pyautogui.locateCenterOnScreen(str(path), confidence=confidence)
        if pos and safe_click(pos.x, pos.y):
            if click:
                pyautogui.moveTo(pos.x, pos.y, duration=0.2)
                pyautogui.click()
                time.sleep(delay)
            return pos
        time.sleep(0.3)
    self.log_new(f"⚠️ Image not found on screen: {path}")
    return None


def click_reload_twice(self, driver, worker_id):

    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        bframe = None
        for fr in iframes:
            src = fr.get_attribute("src") or ""
            if "bframe" in src or "api2/bframe" in src:
                bframe = fr
                break

        if not bframe:
            self.log(
                f"[W{worker_id}] ❌ reload: bframe iframe not found (challenge has not opened yet)"
            )
            return False

        driver.switch_to.frame(bframe)
        try:
            btn = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.ID, "recaptcha-reload-button"))
            )
            driver.execute_script("arguments[0].click();", btn)
            driver.execute_script("arguments[0].click();", btn)
            self.log(f"[W{worker_id}] 🔄 Reload clicked through Selenium (bframe)")
            return True
        finally:
            driver.switch_to.default_content()

    except Exception as e:
        self.log_new(f"[W{worker_id}] ❌ reload error: {type(e).__name__}: {e}")
        return False


def is_captcha_stuck(self, worker_id, limit=8):

    start_time = self.captcha_start_time.get(worker_id)

    if start_time is None:
        return False

    elapsed = time.time() - start_time

    self.log(f"DEBUG W{worker_id}: {elapsed:.1f}s")

    return elapsed > limit


def is_session_expired(self, driver):

    try:

        error = driver.find_element(By.ID, "msgErroCaptcha")

        text = error.text.lower()

        return "sessão expirada" in text or "sess" in text and "expirada" in text

    except Exception:
        return False


def clear_browser_cache(self, driver):

    try:

        self.log_new("🧹 Clearing Chrome cache...")

        driver.execute_cdp_cmd("Network.clearBrowserCache", {})

        driver.execute_cdp_cmd("Network.clearBrowserCookies", {})

        self.log_new("✅ Cache cleared")

        return True

    except Exception as e:

        self.log_new(f"❌ Error clearing cache: {e}")

        return False


def check_session_after_download(self, driver, worker_id):
    if self.is_session_expired(driver):
        self.log(f"⚠️ Worker {worker_id} — session expired after download click")
        try:
            self.ensure_login(driver)
            self.log(f"✅ Worker {worker_id} — logged in again")
        except Exception as e:
            self.log(f"❌ Worker {worker_id} — login retry failed: {e}")
        return False
    return True


def _is_new_pdf_stable(folder, previous_names):

    for file in folder.glob("*.pdf"):
        if file.name in previous_names:
            continue
        if Path(str(file) + ".crdownload").exists():
            continue
        try:
            size1 = file.stat().st_size
            if size1 == 0:
                continue
            time.sleep(0.5)
            size2 = file.stat().st_size
        except FileNotFoundError:
            continue
        if size1 == size2:
            return file
    return None


def wait_for_download_button(self, driver, worker_id, timeout=60):
    self.log(f"[W{worker_id}] 🔘 waiting for download button...")

    folder = Path(self.download_dirs[worker_id])
    leftover_files = list(folder.glob("*.crdownload"))
    if leftover_files:
        self.log_new(
            f"[W{worker_id}] 🗑 removing {len(leftover_files)} .crdownload residual(is)"
        )
        for f in leftover_files:
            try:
                f.unlink()
            except Exception:
                pass

    previous_pdfs = {f.name for f in folder.glob("*.pdf")}
    attempts_without_signal = 0
    MAX_RECLICKS = 2

    t0 = time.time()
    clicked = False

    while time.time() - t0 < timeout:

        if self.is_session_expired(driver):
            self.log(f"[W{worker_id}] ⚠️ session expired — aborting")
            try:
                self.ensure_login(driver)
                self.log(f"[W{worker_id}] ✅ logged in again")
            except Exception as e:
                self.log(f"[W{worker_id}] ❌ login retry failed: {e}")
            return None

        folder = Path(self.download_dirs[worker_id])
        new_pdf = _is_new_pdf_stable(folder, previous_pdfs)
        if new_pdf:
            self.log(f"✅ Worker {worker_id} PDF downloaded")
            return str(new_pdf)

        in_progress = list(folder.glob("*.crdownload"))
        if in_progress:
            self.log(f"[W{worker_id}] ⏳ download in progress — waiting for file...")
            pdf_path = self.wait_for_download(worker_id, previous_files=previous_pdfs)
            if pdf_path and Path(pdf_path).exists():
                self.log(f"✅ Worker {worker_id} PDF downloaded")
                return str(pdf_path)
            session_ok = self.check_session_after_download(driver, worker_id)
            if not session_ok:
                return None
            self.log(f"❌ Worker {worker_id} download timed out")
            return None

        if not clicked:
            try:
                btn = driver.find_element(By.ID, "captchaButton")
                visible = btn.is_displayed()
                enabled = btn.is_enabled()
                disabled_attr = btn.get_attribute("disabled")
                self.log(
                    f"[W{worker_id}] 🔘 captchaButton visible={visible} enabled={enabled} disabled={disabled_attr} t={time.time()-t0:.1f}s"
                )

                driver.execute_script("arguments[0].scrollIntoView(true);", btn)
                pause(0.3)
                pause(DELAY_CAPTCHA)
                driver.execute_script("arguments[0].click();", btn)
                self.log(
                    f"[W{worker_id}] 🖱 download button clicked t={time.time() - t0:.1f}s"
                )
                clicked = True

                wait_start_time = time.time()
                while time.time() - wait_start_time < 5:
                    if list(folder.glob("*.crdownload")):
                        self.log(
                            f"[W{worker_id}] ✅ .crdownload detected — download started"
                        )
                        break
                    time.sleep(0.3)
                else:
                    attempts_without_signal += 1
                    new_pdf = _is_new_pdf_stable(folder, previous_pdfs)
                    if new_pdf:
                        self.log(
                            f"✅ Worker {worker_id} PDF downloaded (no visible .crdownload)"
                        )
                        return str(new_pdf)
                    try:
                        visible_now = driver.find_element(
                            By.ID, "captchaButton"
                        ).is_displayed()
                    except Exception:
                        visible_now = False
                    if not visible_now or attempts_without_signal > MAX_RECLICKS:
                        self.log(
                            f"[W{worker_id}] ⚠️ .crdownload did not appear; not clicking again "
                            f"(button visible={visible_now}, attempts={attempts_without_signal}) — waiting for the file"
                        )
                        time.sleep(1)
                        continue
                    self.log(
                        f"[W{worker_id}] ⚠️ .crdownload did not appear — trying again t={time.time()-t0:.1f}s"
                    )
                    clicked = False
                    time.sleep(1)
                    continue

                self.log(f"⏳ Worker {worker_id} waiting for download...")
                pdf_path = self.wait_for_download(
                    worker_id, previous_files=previous_pdfs
                )
                if pdf_path and Path(pdf_path).exists():
                    self.log(f"✅ Worker {worker_id} PDF downloaded")
                    return str(pdf_path)
                session_ok = self.check_session_after_download(driver, worker_id)
                if not session_ok:
                    return None
                self.log(
                    f"[W{worker_id}] 🔄 download did not finish — trying to click again"
                )
                clicked = False
                continue

            except NoSuchElementException:
                self.log(
                    f"[W{worker_id}] ⏳ #captchaButton not found t={time.time()-t0:.1f}s"
                )
                time.sleep(1)
                continue
            except Exception as e:
                self.log(
                    f"[W{worker_id}] ❌ error waiting for button: {type(e).__name__}: {e}"
                )
                time.sleep(1)
                continue
        else:
            time.sleep(0.5)

    self.log(f"[W{worker_id}] ❌ timeout {timeout}s waiting for download button")
    return None
