import os
import time
import threading
import json
import websocket
import requests as http_requests
from pathlib import Path

import requests
import undetected_chromedriver as uc
from a_selenium2df import get_df
from selenium.webdriver.support import expected_conditions
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException
import pandas as pd
from PrettyColorPrinter import add_printer

add_printer(True)
from config.paths import PROFILE_PATH, DOWNLOAD_DIR
from config.settings import WAIT_MEDIUM
from utils.log_utils import logger


import ctypes
from ctypes import wintypes


class _VS_FIXEDFILEINFO(ctypes.Structure):
    _fields_ = [
        ("dwSignature", wintypes.DWORD),
        ("dwStrucVersion", wintypes.DWORD),
        ("dwFileVersionMS", wintypes.DWORD),
        ("dwFileVersionLS", wintypes.DWORD),
        ("dwProductVersionMS", wintypes.DWORD),
        ("dwProductVersionLS", wintypes.DWORD),
        ("dwFileFlagsMask", wintypes.DWORD),
        ("dwFileFlags", wintypes.DWORD),
        ("dwFileOS", wintypes.DWORD),
        ("dwFileType", wintypes.DWORD),
        ("dwFileSubtype", wintypes.DWORD),
        ("dwFileDateMS", wintypes.DWORD),
        ("dwFileDateLS", wintypes.DWORD),
    ]


def _get_browser_major_version(browser_bin):

    try:
        ver = ctypes.windll.version
        path = str(browser_bin)
        size = ver.GetFileVersionInfoSizeW(path, None)
        if not size:
            return None
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(path, 0, size, buf):
            return None
        lp = ctypes.c_void_p()
        ln = wintypes.UINT()
        if not ver.VerQueryValueW(buf, "\\", ctypes.byref(lp), ctypes.byref(ln)):
            return None
        info = ctypes.cast(lp, ctypes.POINTER(_VS_FIXEDFILEINFO)).contents
        return info.dwFileVersionMS >> 16
    except Exception:
        return None

def _identify_process(pid):

    try:
        import psutil

        return (pid, psutil.Process(pid).create_time())
    except Exception:
        return (pid, None)


def _terminate_process_tree(items):

    try:
        import psutil
    except Exception:
        return

    targets = []
    for pid, created_at in items:
        try:
            p = psutil.Process(pid)
            if created_at is not None and abs(p.create_time() - created_at) > 1:
                continue
            targets.extend(p.children(recursive=True))
            targets.append(p)
        except Exception:
            continue

    for p in targets:
        try:
            p.kill()
        except Exception:
            pass

    try:
        psutil.wait_procs(targets, timeout=5)
    except Exception:
        pass


def _terminate_profile_processes(profile_path):

    try:
        import psutil

        target = os.path.normcase(os.path.normpath(str(profile_path)))
        items = []
        for p in psutil.process_iter(["pid", "cmdline"]):
            try:
                for arg in p.info.get("cmdline") or []:
                    if arg.lower().startswith("--user-data-dir="):
                        value = arg.split("=", 1)[1].strip('"')
                        if os.path.normcase(os.path.normpath(value)) == target:
                            items.append((p.info["pid"], None))
                        break
            except Exception:
                continue

        if items:
            _terminate_process_tree(items)
        return len(items)
    except Exception as e:
        print(f"[selenium] error cleaning profile processes: {e}")
        return 0


class _SmallWindowChromeOptions(uc.ChromeOptions):


    _IGNORED_ARGS = ("--window-size=1920,1080", "--start-maximized")

    def add_argument(self, argument):
        if argument in self._IGNORED_ARGS:
            return
        super().add_argument(argument)


class SeleniumController:
    BROWSER = "edge"

    def __init__(self):
        self.driver = None
        self.driver_lock = threading.RLock()
        self._remote_debug_port = None
        self.tab_monitor_active = False
        self.tab_monitor_thread = None
        self.block_tab_closing = False
        self.worker_id = None

    def start_tab_monitor(self):
        if self.tab_monitor_thread and self.tab_monitor_thread.is_alive():
            return
        self.tab_monitor_active = True

        def tab_monitor_loop():
            while self.tab_monitor_active:
                if not self.driver:
                    time.sleep(0.5)
                    continue
                if self.block_tab_closing:
                    time.sleep(0.5)
                    continue
                try:
                    tabs = self.driver.window_handles
                    if len(tabs) > 1:
                        self.close_extra_tabs()
                except Exception as e:
                    print(f"[MONITOR ERROR] {e}")
                    break
                time.sleep(0.5)

        self.tab_monitor_thread = threading.Thread(target=tab_monitor_loop, daemon=True)
        self.tab_monitor_thread.start()

    def _mark_profile_as_closed_normally(self, profile_path):

        import json
        from pathlib import Path

        prefs_path = Path(profile_path) / "Default" / "Preferences"
        if not prefs_path.exists():
            return

        try:
            with open(prefs_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            data.setdefault("profile", {})
            data["profile"]["exit_type"] = "Normal"
            data["profile"]["exited_cleanly"] = True

            with open(prefs_path, "w", encoding="utf-8") as f:
                json.dump(data, f)
        except Exception as e:
            print(f"[selenium] could not correct Preferences: {e}")

    def start(self):
        browser = SeleniumController.BROWSER
        worker_id = getattr(self, "worker_id", 1)

        profile_path = Path(PROFILE_PATH) / browser / f"profile_{worker_id}"
        profile_path.mkdir(parents=True, exist_ok=True)
        download_dir = Path(DOWNLOAD_DIR) / f"worker_{worker_id}"
        download_dir.mkdir(parents=True, exist_ok=True)
        self.profile_path = profile_path

        prefs = {
            "download.default_directory": str(download_dir.resolve()),
            "download.prompt_for_download": False,
            "plugins.always_open_pdf_externally": True,
            "profile.password_manager_leak_detection": False,
            "download.open_pdf_in_system_reader": False,
            "download.extensions_to_open": "",
            "download.manager.showWhenStarting": False,
            "download.show_download_insights": False,
            "browser.download.animateNotifications": False,
            "download.shelf.enabled": False,
            "download.show_download_in_shelf": False,
            "credentials_enable_service": False,
            "profile.password_manager_enabled": False,
            "download_bubble.partial_view_enabled": False,
        }

        WINDOW_WIDTH = 480
        WINDOW_HEIGHT = 720

        prefs["browser.window_placement"] = {
            "left": (worker_id - 1) * WINDOW_WIDTH,
            "top": 0,
            "right": worker_id * WINDOW_WIDTH,
            "bottom": WINDOW_HEIGHT,
            "maximized": False,
        }

        debug_port = 9200 + worker_id
        self._remote_debug_port = debug_port

        self._wait_for_stable_network()
        self._release_profile(profile_path)
        self._mark_profile_as_closed_normally(profile_path)

        if browser in ("edge", "chrome", "brave"):
            browser_paths = {
                "edge": [
                    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                ],
                "chrome": [
                    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                ],
                "brave": [
                    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
                    r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
                    r"C:\Users\fs271\AppData\Local\BraveSoftware\Brave-Browser\Application\brave.exe",
                ],
            }
            browser_bin = next(
                (path for path in browser_paths[browser] if Path(path).exists()),
                None,
            )
            if not browser_bin:
                raise RuntimeError(f"Browser {browser} not found.")

            options = _SmallWindowChromeOptions()
            options.binary_location = browser_bin
            options.add_argument(f"--window-size={WINDOW_WIDTH},{WINDOW_HEIGHT}")
            options.add_argument(
                f"--window-position={(worker_id - 1) * WINDOW_WIDTH},0"
            )
            options.add_argument(f"--user-data-dir={profile_path}")
            options.add_argument("--profile-directory=Default")
            options.add_argument(f"--remote-debugging-port={debug_port}")
            options.add_experimental_option("prefs", prefs)
            self._apply_common_flags(options)
            browser_version = _get_browser_major_version(browser_bin)
            print(
                f"[selenium] browser: {browser_bin} | detected major version: {browser_version}"
            )
            try:
                self.driver = uc.Chrome(
                    options=options,
                    version_main=browser_version,
                    use_subprocess=False,
                )
            except Exception:
                self._release_profile(profile_path)
                raise

        elif browser == "firefox":
            raise ValueError(
                "Firefox is not compatible with undetected_chromedriver. "
                "Configure BROWSER as 'chrome', 'edge' or 'brave'."
            )

        else:
            raise ValueError(f"Unknown browser: {browser}")
        self.download_dir = download_dir
        self.profile_path = profile_path

        self.driver.set_window_size(WINDOW_WIDTH, WINDOW_HEIGHT)

        pos_x = (worker_id - 1) * WINDOW_WIDTH
        pos_y = 0
        try:
            self.driver.set_window_position(pos_x, pos_y)
        except Exception as e:
            print(
                f"[selenium] could not position worker window {worker_id}: {e}"
            )

        try:
            self.driver.command_executor._client_config.timeout = 30

            import urllib3

            self.driver.command_executor._conn = urllib3.PoolManager(
                timeout=self.driver.command_executor._client_config.timeout,
                maxsize=10,
                block=False,
            )
        except Exception as e:
            print(
                f"[selenium] could not set command_executor timeout/pool: {e}"
            )

        return self.driver

    def _release_profile(self, profile_path):

        n = _terminate_profile_processes(profile_path)
        if n:
            logger.warning(
                "⚠️ Worker %s: %d browser process(es) still used %s — terminated",
                getattr(self, "worker_id", "?"),
                n,
                profile_path,
            )
            time.sleep(1.0)

    def _apply_common_flags(self, options):

        options.add_argument("--disable-notifications")
        options.add_argument("--disable-infobars")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument(
            "--disable-features=DownloadBubble,DownloadBubbleV2,DownloadShelf"
        )
        options.add_argument("--disable-download-notification")
        options.add_argument("--remote-allow-origins=*")
        options.add_argument("--disable-session-crashed-bubble")

    def clear_download_history(self):

        current_tab = None
        new_tab = None
        try:
            self.block_tab_closing = True
            current_tab = self.driver.current_window_handle
            tabs_before = set(self.driver.window_handles)

            self.driver.execute_script("window.open('');")

            deadline = time.time() + 3
            while time.time() < deadline:
                tabs_now = set(self.driver.window_handles)
                new_tabs = tabs_now - tabs_before
                if new_tabs:
                    new_tab = new_tabs.pop()
                    break
                time.sleep(0.1)

            if not new_tab:
                print("[clear_downloads] new tab did not appear")
                return

            self.driver.switch_to.window(new_tab)
            self.driver.get("chrome://downloads/")
            time.sleep(1.0)

            result = self.driver.execute_script("""
                try {
                    const mgr = document.querySelector('downloads-manager');
                    if (!mgr) return 'no-manager';
                    const root = mgr.shadowRoot;
                    if (!root) return 'no-shadow';

                    if (typeof mgr.clearAll === 'function') { mgr.clearAll(); return 'clearAll-direct'; }

                    function findClearBtn(el) {
                        if (!el) return null;
                        const sr = el.shadowRoot || el;
                        const btn = sr.querySelector('#clearAll') || sr.querySelector('[id*=clear]');
                        if (btn) return btn;
                        for (const child of sr.querySelectorAll('*')) {
                            const found = findClearBtn(child);
                            if (found) return found;
                        }
                        return null;
                    }

                    const toolbar = root.querySelector('#toolbar') || root.querySelector('downloads-toolbar');
                    if (toolbar) {
                        const troot = toolbar.shadowRoot || toolbar;
                        const moreBtn = troot.querySelector('#moreActionsButton') ||
                                        troot.querySelector('cr-icon-button');
                        if (moreBtn) moreBtn.click();
                    }
                    return 'menu-opened';
                } catch(e) { return 'err1:' + e.toString(); }
            """)
            time.sleep(0.4)

            result2 = self.driver.execute_script("""
                try {
                    const mgr = document.querySelector('downloads-manager');
                    if (!mgr) return 'no-manager';

                    function findAndClick(el) {
                        if (!el) return false;
                        const sr = el.shadowRoot || el;
                        const candidates = sr.querySelectorAll('button, cr-button, [role=menuitem], paper-item');
                        for (const btn of candidates) {
                            const txt = (btn.textContent || '').toLowerCase().trim();
                            if (txt.includes('clear') || txt.includes('limpar') || btn.id.includes('clear')) {
                                btn.click();
                                return 'clicked:' + (btn.id || txt);
                            }
                        }
                        for (const child of sr.querySelectorAll('*')) {
                            if (child.shadowRoot) {
                                const res = findAndClick(child);
                                if (res) return res;
                            }
                        }
                        return null;
                    }

                    const res = findAndClick(mgr);
                    return res || 'not-found';
                } catch(e) { return 'err2:' + e.toString(); }
            """)

            print(f"[clear_downloads] {result} / {result2}")
            time.sleep(0.3)

        except Exception as e:
            print(f"[clear_downloads] error: {e}")

        finally:
            self.block_tab_closing = False
            try:
                handles = self.driver.window_handles
                if new_tab and new_tab in handles:
                    self.driver.switch_to.window(new_tab)
                    self.driver.close()
                handles = self.driver.window_handles
                if current_tab and current_tab in handles:
                    self.driver.switch_to.window(current_tab)
                elif handles:
                    self.driver.switch_to.window(handles[0])
            except Exception as fe:
                print(f"[clear_downloads] finally error: {fe}")

    def clear_browsing_history(self):

        current_tab = None
        new_tab = None
        try:
            self.block_tab_closing = True
            current_tab = self.driver.current_window_handle
            tabs_before = set(self.driver.window_handles)

            self.driver.execute_script("window.open('');")

            deadline = time.time() + 3
            while time.time() < deadline:
                tabs_now = set(self.driver.window_handles)
                new_tabs = tabs_now - tabs_before
                if new_tabs:
                    new_tab = new_tabs.pop()
                    break
                time.sleep(0.1)

            if not new_tab:
                print("[clear_history] new tab did not appear")
                return

            self.driver.switch_to.window(new_tab)
            self.driver.get("chrome://settings/clearBrowserData")
            time.sleep(1.2)

            result1 = self.driver.execute_script("""
                try {
                    function deepQueryAll(root, sel) {
                        let out = [];
                        try { out = out.concat(Array.from(root.querySelectorAll(sel))); } catch(e) {}
                        const all = root.querySelectorAll('*');
                        for (const el of all) {
                            if (el.shadowRoot) out = out.concat(deepQueryAll(el.shadowRoot, sel));
                        }
                        return out;
                    }
                    const selects = deepQueryAll(document, 'select');
                    for (const sel of selects) {
                        if (sel.id && sel.id.toLowerCase().includes('clearfrom')) {
                            const opts = Array.from(sel.options).map(o => o.textContent.toLowerCase());
                            const idx = opts.findIndex(t => t.includes('todo') || t.includes('all time'));
                            if (idx >= 0) {
                                sel.selectedIndex = idx;
                                sel.dispatchEvent(new Event('change', {bubbles:true}));
                                return 'period-adjusted:' + opts[idx];
                            }
                        }
                    }
                    return 'selector-not-found';
                } catch(e) { return 'err1:' + e.toString(); }
            """)
            time.sleep(0.3)

            result2 = self.driver.execute_script("""
                try {
                    function deepQueryAll(root, sel) {
                        let out = [];
                        try { out = out.concat(Array.from(root.querySelectorAll(sel))); } catch(e) {}
                        const all = root.querySelectorAll('*');
                        for (const el of all) {
                            if (el.shadowRoot) out = out.concat(deepQueryAll(el.shadowRoot, sel));
                        }
                        return out;
                    }
                    const candidates = deepQueryAll(document, 'cr-button, button');
                    for (const btn of candidates) {
                        const txt = (btn.textContent || '').toLowerCase().trim();
                        const id = (btn.id || '').toLowerCase();
                        if (id.includes('clearbrowsingdataconfirm') ||
                            txt.includes('limpar dados') || txt.includes('clear data')) {
                            btn.click();
                            return 'clicked:' + (btn.id || txt);
                        }
                    }
                    return 'button-not-found';
                } catch(e) { return 'err2:' + e.toString(); }
            """)

            print(f"[clear_history] {result1} / {result2}")
            time.sleep(1.5)

        except Exception as e:
            print(f"[clear_history] error: {e}")

        finally:
            self.block_tab_closing = False
            try:
                handles = self.driver.window_handles
                if new_tab and new_tab in handles:
                    self.driver.switch_to.window(new_tab)
                    self.driver.close()
                handles = self.driver.window_handles
                if current_tab and current_tab in handles:
                    self.driver.switch_to.window(current_tab)
                elif handles:
                    self.driver.switch_to.window(handles[0])
            except Exception as fe:
                print(f"[clear_history] finally error: {fe}")

    def _wait_for_stable_network(self, timeout=30):
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = requests.get("https://www.google.com", timeout=5)
                if r.status_code == 200:
                    return
            except:
                pass
            time.sleep(3)
        raise RuntimeError("❌ Unstable network")

    def stop(self):
        self.tab_monitor_active = False

        pids_to_kill = []
        driver = self.driver
        if driver:
            for getter in (
                lambda: driver.service.process.pid,
                lambda: driver.browser_pid,
            ):
                try:
                    pid = getter()
                    if pid:
                        pids_to_kill.append(_identify_process(pid))
                except Exception:
                    pass

            def _quit():
                try:
                    driver.quit()
                except Exception:
                    pass

            t = threading.Thread(target=_quit, daemon=True)
            t.start()
            t.join(timeout=10)
            if t.is_alive():
                logger.warning(
                    "⚠️ Worker %s: driver.quit() did not respond within 10s — forcing termination by PID",
                    getattr(self, "worker_id", "?"),
                )

        try:
            _terminate_process_tree(pids_to_kill)
            profile = getattr(self, "profile_path", None)
            if profile:
                _terminate_profile_processes(profile)
        except Exception as e:
            print(f"[selenium] error forcing process termination: {e}")

    def close_extra_tabs(self):
        try:
            tabs = self.driver.window_handles
            if len(tabs) <= 1:
                return
            main_tab = tabs[0]
            for tab in tabs[1:]:
                try:
                    self.driver.switch_to.window(tab)
                    url = self.driver.current_url
                    if "downloads" in url:
                        continue
                    self.driver.close()
                except Exception:
                    pass
            self.driver.switch_to.window(main_tab)
        except Exception as e:
            print(f"Error closing tabs: {e}")

    def wait_for_element(self, by, value, timeout=WAIT_MEDIUM):
        return WebDriverWait(self.driver, timeout).until(
            expected_conditions.presence_of_element_located((by, value))
        )

    def wait_for_clickable(self, by, value, timeout=WAIT_MEDIUM):
        return WebDriverWait(self.driver, timeout).until(
            expected_conditions.element_to_be_clickable((by, value))
        )

    def safe_click(self, by, value, timeout=WAIT_MEDIUM):
        try:
            el = self.wait_for_clickable(by, value, timeout=timeout)
            el.click()
            return True
        except Exception as e:
            print(f"[selenium] safe_click failed ({by},{value}): {e}")
            return False

    def element_exists(self, by, value):
        try:
            self.driver.find_element(by, value)
            return True
        except NoSuchElementException:
            return False

    def get_iframe_by_src_contains(self, partial_src):
        iframes = self.driver.find_elements(By.TAG_NAME, "iframe")
        for fr in iframes:
            try:
                src = fr.get_attribute("src") or ""
                if partial_src in src:
                    return fr
            except Exception:
                continue
        return None

    def is_download_error_popup_visible(self):
        try:
            popup = self.driver.find_element(
                By.XPATH, "//div[contains(text(),'Erro') or contains(text(),'erro')]"
            )
            return popup.is_displayed()
        except:
            return False

    def _is_file_stable(self, path, attempts=5, interval=0.5):
        try:
            sizes_equal = 0
            previous_size = -1
            for _ in range(attempts):
                size = os.path.getsize(path)
                if size == previous_size:
                    sizes_equal += 1
                else:
                    sizes_equal = 0
                previous_size = size
                if sizes_equal >= 2:
                    return True
                time.sleep(interval)
        except FileNotFoundError:
            return False
        return False
