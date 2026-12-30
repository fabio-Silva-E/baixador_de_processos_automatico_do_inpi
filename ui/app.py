import os
import logging
import subprocess
import threading
import time
import sys
import shutil
import re
import ctypes
import faulthandler
import traceback
from collections import deque
from datetime import datetime
import psutil
import os
from pathlib import Path
from config.paths import BASE_DIR



def _configure_job_object_to_kill_children():

    import ctypes

    try:
        JobObjectExtendedLimitInformation = 9
        JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_ulonglong),
                ("WriteOperationCount", ctypes.c_ulonglong),
                ("OtherOperationCount", ctypes.c_ulonglong),
                ("ReadTransferCount", ctypes.c_ulonglong),
                ("WriteTransferCount", ctypes.c_ulonglong),
                ("OtherTransferCount", ctypes.c_ulonglong),
            ]

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.c_uint32),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", ctypes.c_uint32),
                ("SchedulingClass", ctypes.c_uint32),
            ]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        kernel32 = ctypes.windll.kernel32

        job = kernel32.CreateJobObjectW(None, None)

        if not job:
            print(
                "⚠️ Could not create Job Object — automatic cleanup of orphan Chrome processes disabled"
            )
            return None

        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE

        kernel32.SetInformationJobObject(
            job,
            JobObjectExtendedLimitInformation,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )

        current_process = kernel32.GetCurrentProcess()

        ok = kernel32.AssignProcessToJobObject(job, current_process)

        if not ok:
            print("⚠️ Could not associate the process with the Job Object")
            return None

        print(
            "🔒 Job Object configured — Chrome processes opened by this program will be closed with it, even if forcefully terminated."
        )

        return job

    except Exception as e:
        print(f"⚠️ Error configuring Job Object: {e}")
        return None


def _ensure_single_instance():

    import ctypes

    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW(None, False, "SeleniumBase_InterfaceExtracao_Mutex")
        ERROR_ALREADY_EXISTS = 183
        return ctypes.GetLastError() != ERROR_ALREADY_EXISTS

    except Exception as e:
        print(f"⚠️ Error checking single instance: {e}")
        return True


def _clean_orphan_processes():

    try:
        base = str(BASE_DIR).replace("'", "''")

        command = (
            "Get-CimInstance Win32_Process -Filter "
            "\"Name='chromedriver.exe' or Name='chrome.exe'\" "
            "| Where-Object { $_.CommandLine -like '*" + base + "*' } "
            "| Select-Object -ExpandProperty ProcessId"
        )

        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=15,
        )

        pids = [p.strip() for p in result.stdout.splitlines() if p.strip().isdigit()]

        for pid in pids:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/PID", pid], capture_output=True, timeout=5
                )
            except Exception:
                pass

        if pids:
            print(
                f"🧹 {len(pids)} orphan process(es) from previous runs terminated."
            )

    except Exception as e:
        print(f"⚠️ Could not check orphan processes: {e}")


def _clean_webdriver_manager_lock():

    try:
        wdm_folder = Path.home() / ".wdm"

        if not wdm_folder.exists():
            return

        locks = list(wdm_folder.glob(".wdm-lock-*"))

        for lock in locks:
            try:
                lock.unlink()
                print(f"🔓 Stuck webdriver-manager lock removed: {lock.name}")
            except Exception as e:
                print(f"⚠️ Could not remove lock {lock.name}: {e}")

    except Exception as e:
        print(f"⚠️ Could not check webdriver-manager locks: {e}")


from config.settings import URL_INPI, WAIT_FACTOR, set_wait_factor
from core.perfil_manager import reset_all_profiles
from core.selenium_controller import SeleniumController
from core.licenca import days_remaining
from openpyxl import Workbook, load_workbook

from PyQt5.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QLineEdit,
    QListWidget,
    QLabel,
    QApplication,
    QTextEdit,
    QMessageBox,
    QComboBox,
    QFileDialog,
    QInputDialog,
)
from PyQt5.QtCore import QTimer, QDateTime, pyqtSignal, QProcess, Qt
from PyQt5.QtGui import QTextOption


from ui.alert_menssenger import show_toast
from .vpn_manager import VPNManager
from core.worker_manager import (
    _process_next,
    _worker_error,
    _finish_current_process,
)
from core.download_manager import (
    _rename_pdf_for_process,
    _pdf_downloaded_successfully,
    wait_for_download,
)
from core.login_manager import (
    login_three_tabs,
    login_inpi,
    ensure_login,
    ensure_petition_access,
    release_petition_access,
    restart_worker_session,
)
from core.processo_manager import (
    select_process,
    update_process_list,
    remove_processes_from_file,
    open_process_details,
    try_click_pdf_button,
    possui_servico_389_ou_394,
    possui_servico_389_ou_394_logos,
    possui_servico_332,
    _register_completed_process,
    _retry_current_process,
    _pdf_flow,
)
from core.captcha_manager import (
    start_captcha_monitor,
    _captcha_monitor_loop,
    start_auto_solver,
    detect_worker_with_captcha,
    _solver_button_loop,
    stop_auto_solver,
    click_solver_button,
    click_try_again,
    handle_captcha_modal,
    selenium_get_recaptcha_iframe,
    click_image,
    click_reload_twice,
    is_captcha_stuck,
    check_session_after_download,
    is_session_expired,
    wait_for_download_button,
)
from utils.log_utils import logger
from utils.app_storage import CONFIG_LOG_DIR, CREDENTIALS_DIR, SETTINGS_DIR
from utils.date import update_folder_date


def global_exception(exc_type, exc_value, exc_traceback):
    logger.critical("FATAL ERROR", exc_info=(exc_type, exc_value, exc_traceback))


sys.excepthook = global_exception


class MainApp(QWidget):
    reset_all_profiles = reset_all_profiles
    days_remaining = days_remaining
    wait_for_download_button = wait_for_download_button
    is_captcha_stuck = is_captcha_stuck
    check_session_after_download = check_session_after_download
    is_session_expired = is_session_expired
    click_reload_twice = click_reload_twice
    start_captcha_monitor = start_captcha_monitor
    _captcha_monitor_loop = _captcha_monitor_loop
    _pdf_flow = _pdf_flow
    start_auto_solver = start_auto_solver
    detect_worker_with_captcha = detect_worker_with_captcha
    _solver_button_loop = _solver_button_loop
    stop_auto_solver = stop_auto_solver
    click_solver_button = click_solver_button
    click_try_again = click_try_again
    handle_captcha_modal = handle_captcha_modal
    selenium_get_recaptcha_iframe = selenium_get_recaptcha_iframe
    click_image = click_image
    log_signal = pyqtSignal(str)
    ip_signal = pyqtSignal(str)
    selenium_ready_signal = pyqtSignal(bool, str)
    profiles_reset_signal = pyqtSignal()
    select_process = select_process
    update_process_list = update_process_list
    _process_next = _process_next
    _worker_error = _worker_error
    _finish_current_process = _finish_current_process
    _retry_current_process = _retry_current_process
    try_click_pdf_button = try_click_pdf_button
    possui_servico_389_ou_394 = possui_servico_389_ou_394
    possui_servico_389_ou_394_logos = possui_servico_389_ou_394_logos
    possui_servico_332 = possui_servico_332
    _register_completed_process = _register_completed_process
    open_process_details = open_process_details
    login_three_tabs = login_three_tabs
    login_inpi = login_inpi
    ensure_login = ensure_login
    restart_worker_session = restart_worker_session
    ensure_petition_access = ensure_petition_access
    release_petition_access = release_petition_access
    _rename_pdf_for_process = _rename_pdf_for_process
    _pdf_downloaded_successfully = _pdf_downloaded_successfully
    wait_for_download = wait_for_download

    def __init__(self):
        super().__init__()
        self._pending_ui_logs = []
        self._driver_locks = {
            1: threading.RLock(),
            2: threading.RLock(),
            3: threading.RLock(),
            4: threading.RLock(),
        }
        fault_log = open(CONFIG_LOG_DIR / "faulthandler.log", "w", encoding="utf-8")

        faulthandler.enable(file=fault_log)

        self._fatal_log = open(CONFIG_LOG_DIR / "fatal_dump.log", "a", encoding="utf-8")
        self._fatal_log.write(
            f"\n=== start {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n"
        )
        self._fatal_log.flush()
        faulthandler.enable(file=self._fatal_log)

        self._fault_log = fault_log
        self.FAULT_LOG_MAX_BYTES = 10 * 1024 * 1024

        self._heartbeat_timer = QTimer(self)
        self._heartbeat_timer.timeout.connect(self._heartbeat)
        self._heartbeat_timer.start(60 * 1000)
        process = psutil.Process(os.getpid())
        self.tab_monitor_active = False
        self.tab_monitor_thread = None

        self.log_new(f"RAM: {process.memory_info().rss / 1024 / 1024:.0f} MB")
        self.solver_img = BASE_DIR / "assets" / "solver_button.png"

        print(self.solver_img)
        print(self.solver_img.exists())
        self.reload_img = BASE_DIR / "assets" / "reload_button.png"
        self.modal_try_again_img = BASE_DIR / "assets" / "modal_try_again.png"
        self.try_again_button_image = BASE_DIR / "assets" / "botao_try_again.png"
        self.pyautogui_lock = threading.Lock()

        for img in (
            self.solver_img,
            self.reload_img,
            self.modal_try_again_img,
            self.try_again_button_image,
        ):
            if not Path(img).exists():
                self.log_new(f"❌ File not found: {img}")
        self.captcha_state = {1: False, 2: False, 3: False, 4: False}
        self.captcha_retry = {1: False, 2: False, 3: False, 4: False}

        self.log_signal.connect(self._log_ui)
        QApplication.instance().aboutToQuit.connect(
            lambda: logger.error("🔎 aboutToQuit — the Qt loop is shutting down")
        )
        self.selenium_ready_signal.connect(self._on_selenium_ready)
        self.profiles_reset_signal.connect(self._on_profiles_reset)

        self.attempts_per_process = {}
        self.MAX_ATTEMPTS = 2

        self.download_dirs = {}

        self.stop_loop = False
        self.loop_active = False

        self._worker_count = 3

        self.processing = {1: False, 2: False, 3: False, 4: False}

        self.DOWNLOAD_RESET_LIMIT = 5000
        self._downloads_since_reset = 0
        self._reset_counter_lock = threading.Lock()
        self._resetting_profiles = False
        self._auto_reset_in_progress = False

        self.current_number = {1: None, 2: None, 3: None, 4: None}

        self.process_index = 0
        self.total_processes = 0
        self.extracted_processes = 0
        self.discarded_processes_file = str(Path(BASE_DIR) / "processos_descartados.txt")
        self.process_workspace = Path(BASE_DIR)
        self.completed_processes_file = str(
            self.process_workspace / "processos_concluidos.txt"
        )
        self.processes = []
        self.completed_processes = set()

        # False = possui_servico_389_ou_394 (padrão) | True = possui_servico_389_ou_394_logos
        # (atributo simples: lido pelas threads dos workers, sem tocar em widgets)
        self._service_filter_mode = "padrao"
        self._alerted_due_folders = set()

        self.vpn = VPNManager()

        self._create_interface()
        for message in self._pending_ui_logs:
            self.log_signal.emit(message)
        self._pending_ui_logs.clear()

        self.load_window_position()

        self._start_ip_monitor()
        self._setup_research_date_alerts()
        saved_process_file = self._saved_process_file()
        if saved_process_file and saved_process_file.exists():
            self._set_process_workspace(saved_process_file.parent)
            self.update_process_list(saved_process_file)
        else:
            self._load_completed_processes()
            self.update_process_list()

        self.processes = [
            p for p in self.processes if p not in self.completed_processes
        ]
        for wid in (1, 2, 3, 4):
            folder = self.process_workspace / "pdfs" / f"worker_{wid}"
            folder.mkdir(parents=True, exist_ok=True)
            self.download_dirs[wid] = folder
        self.load_users_from_excel()

        for u in self.users:
            self.user_combo.addItem(u["user"])
            self.user_combo_2.addItem(u["user"])
            self.user_combo_3.addItem(u["user"])
            self.user_combo_4.addItem(u["user"])

        for worker_id in range(1, 5):
            combo = getattr(self, "user_combo" if worker_id == 1 else f"user_combo_{worker_id}")
            combo.currentIndexChanged.connect(
                lambda index, wid=worker_id: self.on_user_selected(index, wid)
            )

        self.load_settings()

        self._update_worker4_visibility()

    def _rotate_faulthandler_log(self):

        try:
            if os.path.getsize(CONFIG_LOG_DIR / "faulthandler.log") < self.FAULT_LOG_MAX_BYTES:
                return

            faulthandler.cancel_dump_traceback_later()
            self._fault_log.close()

            self._fault_log = open(CONFIG_LOG_DIR / "faulthandler.log", "w", encoding="utf-8")
            faulthandler.enable(file=self._fatal_log)

        except Exception as e:
            print(f"⚠️ Could not rotate faulthandler.log: {e}")

    def _heartbeat(self):
        try:
            import ctypes

            p = psutil.Process(os.getpid())
            kernel32 = ctypes.windll.kernel32
            user32 = ctypes.windll.user32
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            user32.GetGuiResources.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            h = kernel32.GetCurrentProcess()
            gdi = user32.GetGuiResources(h, 0)
            usr = user32.GetGuiResources(h, 1)
            logging.getLogger("CRASH").info(
                "💓 RAM=%.0fMB threads=%d handles=%d gdi=%d user=%d extracted=%d/%d downloads_since_reset=%d",
                p.memory_info().rss / 1024 / 1024,
                threading.active_count(),
                p.num_handles(),
                gdi,
                usr,
                self.extracted_processes,
                self.total_processes,
                self._downloads_since_reset,
            )
        except Exception:
            pass

    def _create_interface(self):
        self.setWindowTitle("INPI - vs(1.6)")
        self.setGeometry(50, 30, 700, 50)

        self.layout = QHBoxLayout(self)

        login_column = QVBoxLayout()

        self.label_ip = QLabel("🌍 IP: ---")
        login_column.addWidget(self.label_ip)

        self.btn_tab_monitor = QPushButton("🧠 Tab monitor: ON")
        self.btn_tab_monitor.setCheckable(True)
        self.btn_tab_monitor.setChecked(True)
        self._tab_monitor_enabled = True
        self.btn_tab_monitor.clicked.connect(self.toggle_tab_monitor)

        login_column.addWidget(self.btn_tab_monitor)

        login_column.addWidget(QLabel("Captcha Timeout (seconds)"))

        self.combo_timeout = QComboBox()
        self.combo_timeout.addItem("Select the timeout")
        self.combo_timeout.model().item(0).setEnabled(False)

        self.combo_timeout.addItems(["30", "60", "120", "180", "300"])
        self.combo_timeout.setCurrentText("120")
        self._captcha_timeout = 120
        self.combo_timeout.currentTextChanged.connect(self._on_timeout_changed)

        login_column.addWidget(self.combo_timeout)

        login_column.addWidget(QLabel("⏱ Reload Interval (seconds)"))
        self.reload_interval_combo = QComboBox()
        self.reload_interval_combo.addItems(["1", "2", "3", "5", "8", "10","15","20"])
        self.reload_interval_combo.setCurrentText("3")
        self._reload_interval = 3
        self.reload_interval_combo.currentTextChanged.connect(
            self._on_reload_interval_changed
        )
        login_column.addWidget(self.reload_interval_combo)

        login_column.addWidget(
            QLabel("🐢 Wait factor (1.0 = normal | lower = faster)")
        )
        self.wait_factor_combo = QComboBox()
        self.wait_factor_combo.setToolTip(
            "Scales all robot pauses and timeouts.\n"
            "0.2 = very fast | 1.0 = normal | 2.0 = twice the delay.\n"
            "Applies immediately, without reopening browsers."
        )
        self.wait_factor_combo.addItems(
            [f"{v:g}" for v in (0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)]
        )
        _current_factor = f"{WAIT_FACTOR:g}"
        if self.wait_factor_combo.findText(_current_factor) < 0:
            self.wait_factor_combo.addItem(_current_factor)
        self.wait_factor_combo.setCurrentText(_current_factor)
        self.wait_factor_combo.currentTextChanged.connect(self._on_wait_factor_changed)
        login_column.addWidget(self.wait_factor_combo)

        login_column.addWidget(QLabel("🧵 Worker Count"))
        self.worker_count_combo = QComboBox()
        self.worker_count_combo.addItems(["1", "2", "3", "4"])
        self.worker_count_combo.setCurrentText("3")
        self.worker_count_combo.currentTextChanged.connect(self._on_worker_count_changed)
        login_column.addWidget(self.worker_count_combo)

        login_column.addWidget(QLabel("Login Tab 1"))
        self.user_combo = QComboBox()
        self.user_combo.addItem("Select the INPI user")
        self.user_combo.model().item(0).setEnabled(False)

        self.user_input = QLineEdit()
        self.user_input.setReadOnly(True)

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setReadOnly(True)

        login_column.addWidget(self.user_combo)
        login_column.addWidget(self.user_input)
        login_column.addWidget(self.password_input)

        login_column.addWidget(QLabel("Login Tab 2"))
        self.user_combo_2 = QComboBox()
        self.user_combo_2.addItem("Select the INPI user")
        self.user_combo_2.model().item(0).setEnabled(False)

        self.user_input_2 = QLineEdit()
        self.password_input_2 = QLineEdit()
        self.password_input_2.setEchoMode(QLineEdit.Password)

        login_column.addWidget(self.user_combo_2)
        login_column.addWidget(self.user_input_2)
        login_column.addWidget(self.password_input_2)

        login_column.addWidget(QLabel("Login Tab 3"))
        self.user_combo_3 = QComboBox()
        self.user_combo_3.addItem("Select the INPI user")
        self.user_combo_3.model().item(0).setEnabled(False)

        self.user_input_3 = QLineEdit()
        self.password_input_3 = QLineEdit()
        self.password_input_3.setEchoMode(QLineEdit.Password)

        login_column.addWidget(self.user_combo_3)
        login_column.addWidget(self.user_input_3)
        login_column.addWidget(self.password_input_3)

        self.widget_login_4 = QWidget()
        layout_login_4 = QVBoxLayout(self.widget_login_4)
        layout_login_4.setContentsMargins(0, 0, 0, 0)

        layout_login_4.addWidget(QLabel("Login Tab 4"))
        self.user_combo_4 = QComboBox()
        self.user_combo_4.addItem("Select the INPI user")
        self.user_combo_4.model().item(0).setEnabled(False)

        self.user_input_4 = QLineEdit()
        self.password_input_4 = QLineEdit()
        self.password_input_4.setEchoMode(QLineEdit.Password)

        layout_login_4.addWidget(self.user_combo_4)
        layout_login_4.addWidget(self.user_input_4)
        layout_login_4.addWidget(self.password_input_4)

        self.widget_login_4.setVisible(False)
        login_column.addWidget(self.widget_login_4)

        self.btn_start = QPushButton("🌐 Open INPI website")
        self.btn_start.clicked.connect(self.start_selenium)
        login_column.addWidget(self.btn_start)

        self.btn_reset_login_profiles = QPushButton("🧹 Reset Browser Profiles")
        self.btn_reset_login_profiles.clicked.connect(self.reset_browser_profiles)
        login_column.addWidget(self.btn_reset_login_profiles)

        login_column.addStretch()

        process_column = QVBoxLayout()

        process_column.addWidget(QLabel("📄 Processes"))

        self.btn_process_file = QPushButton("📂 Select process list")
        self.btn_process_file.clicked.connect(self.select_process_file)
        process_column.addWidget(self.btn_process_file)

        self.btn_process_folder = QPushButton("📁 Select process folder")
        self.btn_process_folder.clicked.connect(self.select_process_folder)
        process_column.addWidget(self.btn_process_folder)

        self.btn_create_date_file = QPushButton("📅 Registrar data da pesquisa")
        self.btn_create_date_file.clicked.connect(self.record_workspace_date)
        process_column.addWidget(self.btn_create_date_file)

        self.btn_register_research = QPushButton("📁 Registrar pesquisa")
        self.btn_register_research.clicked.connect(self.record_workspace_research)
        process_column.addWidget(self.btn_register_research)
        self._refresh_research_buttons()

        self.btn_research_interval = QPushButton("⏰ Intervalo de alerta: configurar")
        self.btn_research_interval.clicked.connect(self.configure_research_interval)
        process_column.addWidget(self.btn_research_interval)

        self.btn_start_date_monitor = QPushButton("🔔 Ativar monitor de datas")
        self.btn_start_date_monitor.clicked.connect(self.start_date_monitor)
        process_column.addWidget(self.btn_start_date_monitor)

        self.btn_renomear_pdfs = QPushButton("📁 Abrir renomear_pdfs")
        self.btn_renomear_pdfs.clicked.connect(self.abrir_renomear_pdfs)
        process_column.addWidget(self.btn_renomear_pdfs)

        self.label_process_file = QLabel("Selecione uma lista ou pasta de processos")
        self.label_process_file.setWordWrap(True)
        process_column.addWidget(self.label_process_file)

        self.process_list = QListWidget()
        self.process_list.itemClicked.connect(self.select_process)
        process_column.addWidget(self.process_list)

        self.process_entry = QLineEdit()
        self.process_entry.setPlaceholderText("Process number")
        process_column.addWidget(self.process_entry)

        self.btn_reset_process_profiles = QPushButton(
            "🧹 Reset Browser Profiles"
        )
        self.btn_reset_process_profiles.clicked.connect(self.reset_browser_profiles)
        process_column.addWidget(self.btn_reset_process_profiles)

        self.btn_logos_filter = QPushButton()
        self.btn_logos_filter.setCheckable(True)
        self.btn_logos_filter.setToolTip(
            "Escolhe a função que decide se o processo será extraído:\n"
            "• Padrão: extrai se tiver o serviço 389 ou 394.\n"
            "• Logos: extrai se tiver 389 ou 394 e NÃO tiver nenhum serviço\n"
            "  bloqueador (161, 304, 414, 530, 301, 303, 305, 401, 507).\n"
            "Vale para os próximos processos, sem reabrir os navegadores."
        )
        self.btn_logos_filter.clicked.connect(self.toggle_logos_filter)
        self._refresh_logos_filter_button()
        process_column.addWidget(self.btn_logos_filter)

        self.btn_search = QPushButton("▶ Start extraction")
        self.btn_search.clicked.connect(self.start_batch_processing)
        process_column.addWidget(self.btn_search)

        process_column.addWidget(QLabel("🌐 Browser"))
        self.browser_combo = QComboBox()
        self.browser_combo.addItems(["Edge", "Chrome", "Brave"])
        self.browser_combo.currentTextChanged.connect(self.switch_browser)
        process_column.addWidget(self.browser_combo)

        self.label_status = QLabel("Status: idle")
        process_column.addWidget(self.label_status)

        self.counter_label = QLabel("Processes extracted: 0 / 0")
        self.counter_label.setStyleSheet("font-size: 11pt; font-weight: bold;")
        process_column.addWidget(self.counter_label)

        process_column.addStretch()

        log_column = QVBoxLayout()

        log_column.addWidget(QLabel("🧾 Logs"))

        self.console_log = QTextEdit()
        self.console_log.setReadOnly(True)
        self.console_log.setLineWrapMode(QTextEdit.WidgetWidth)
        self.console_log.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.console_log.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.console_log.setMinimumWidth(0)
        self.console_log.document().setMaximumBlockCount(150)
        self.console_log.setStyleSheet("""
            background-color: white;
            color: black;
            font-family: Consolas;
            font-size: 10pt;
        """)
        log_column.addWidget(self.console_log)

        self.layout.addLayout(login_column, 2)
        self.layout.addLayout(process_column, 2)
        self.layout.addLayout(log_column, 3)

    def select_process_file(self):
        if not self._can_change_process_workspace():
            return
        caminho, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar lista de processos",
            str(BASE_DIR),
            "Planilhas e listas de processos (*.xlsx *.xlsm *.csv);;Excel (*.xlsx *.xlsm);;CSV (*.csv)",
        )
        if caminho:
            source = Path(caminho)
            workspace = source.parent / source.stem
            destination = workspace / source.name
            try:
                workspace.mkdir(parents=True, exist_ok=True)
                if source.resolve() != destination.resolve():
                    if destination.exists():
                        raise FileExistsError(
                            f"Já existe uma lista com esse nome em {workspace}."
                        )
                    shutil.move(str(source), str(destination))
            except Exception as erro:
                QMessageBox.warning(
                    self,
                    "Não foi possível organizar a lista",
                    f"A lista não foi movida para a pasta de trabalho.\n\n{erro}",
                )
                return

            self._set_process_workspace(workspace)
            self._save_process_file(destination)
            self.update_process_list(destination)

    def select_process_folder(self):
        if not self._can_change_process_workspace():
            return
        selected = QFileDialog.getExistingDirectory(
            self, "Selecionar pasta com a lista e os PDFs", str(self.process_workspace)
        )
        if not selected:
            return

        workspace = Path(selected)
        lists = sorted(
            (
                path for path in workspace.iterdir()
                if path.is_file()
                and path.suffix.casefold() in {".xlsx", ".xlsm", ".csv"}
                and not path.name.startswith("~$")
            ),
            key=lambda path: path.name.casefold(),
        )
        if not lists:
            QMessageBox.warning(
                self,
                "Lista não encontrada",
                "A pasta selecionada não contém uma lista .xlsx, .xlsm ou .csv.",
            )
            return
        if len(lists) == 1:
            process_file = lists[0]
        else:
            selected_file, _ = QFileDialog.getOpenFileName(
                self,
                "Selecionar lista dentro da pasta",
                str(workspace),
                "Listas de processos (*.xlsx *.xlsm *.csv)",
            )
            if not selected_file:
                return
            process_file = Path(selected_file)
            if (
                process_file.parent.resolve() != workspace.resolve()
                or process_file.suffix.casefold() not in {".xlsx", ".xlsm", ".csv"}
            ):
                QMessageBox.warning(
                    self,
                    "Lista fora da pasta",
                    "Selecione uma lista .xlsx, .xlsm ou .csv que esteja "
                    "diretamente dentro da pasta escolhida.",
                )
                return

        self._set_process_workspace(workspace)
        self._save_process_file(process_file)
        self.update_process_list(process_file)

    def _can_change_process_workspace(self):
        if self.loop_active:
            QMessageBox.information(
                self, "Extração em andamento",
                "Conclua ou pare a extração antes de trocar a pasta de trabalho.",
            )
            return False
        renamer = getattr(self, "_processo_renomear_pdfs", None)
        if renamer and renamer.state() != QProcess.NotRunning:
            QMessageBox.information(
                self, "Renomeação em andamento",
                "Aguarde a renomeação terminar antes de trocar a pasta de trabalho.",
            )
            return False
        return True

    def _process_file_setting(self):
        return SETTINGS_DIR / "lista_processos_selecionada.txt"

    def _saved_process_file(self):
        setting = self._process_file_setting()
        try:
            path = Path(setting.read_text(encoding="utf-8").strip())
            return path if str(path) != "." else None
        except (OSError, ValueError):
            return None

    def _save_process_file(self, path):
        try:
            self._process_file_setting().write_text(
                str(Path(path)), encoding="utf-8"
            )
        except OSError as erro:
            self.log_new(f"⚠️ Não foi possível salvar a lista selecionada: {erro}")

    def _set_process_workspace(self, workspace):
        self.process_workspace = Path(workspace)
        self.process_workspace.mkdir(parents=True, exist_ok=True)
        self.completed_processes_file = str(
            self.process_workspace / "processos_concluidos.txt"
        )
        self.completed_processes.clear()
        self._load_completed_processes()

        for worker_id in (1, 2, 3, 4):
            folder = self.process_workspace / "pdfs" / f"worker_{worker_id}"
            folder.mkdir(parents=True, exist_ok=True)
            self.download_dirs[worker_id] = folder

            driver = getattr(self, f"driver{worker_id}", None)
            if driver:
                download_path = str(folder.resolve())
                errors = []
                for command in ("Browser.setDownloadBehavior", "Page.setDownloadBehavior"):
                    try:
                        driver.execute_cdp_cmd(
                            command,
                            {"behavior": "allow", "downloadPath": download_path},
                        )
                        break
                    except Exception as erro:
                        errors.append(f"{command}: {erro}")
                else:
                    self.log_new(
                        f"⚠️ Worker {worker_id}: não foi possível atualizar a pasta de "
                        f"download. Feche e reabra o navegador. {'; '.join(errors)}"
                    )
        for worker_id in (1, 2, 3, 4):
            selenium = getattr(self, f"selenium{worker_id}", None)
            if selenium:
                selenium.download_dir = self.download_dirs[worker_id]
        self._apply_workspace_category()

    def _workspace_category(self):
        parts = {part.casefold() for part in self.process_workspace.parts}
        if "arquivos_de_oposicao" in parts:
            return "oposicao"
        if "arquivos_de_prorrogacao" in parts:
            return "prorrogacao"
        if "arquivos_semanais" in parts:
            return "semanal"
        return None

    def _apply_workspace_category(self):
        category = self._workspace_category()
        if category:
            self._service_filter_mode = {
                "oposicao": "332",
                "prorrogacao": "logos",
                "semanal": "padrao",
            }[category]
            self._refresh_logos_filter_button()
        self._refresh_research_buttons()

    def _refresh_research_buttons(self):
        if not hasattr(self, "btn_create_date_file"):
            return
        is_opposition = self._workspace_category() == "oposicao"
        self.btn_create_date_file.setVisible(is_opposition)
        self.btn_register_research.setVisible(not is_opposition)

    def record_workspace_date(self):
        if self._workspace_category() != "oposicao":
            return
        if self.loop_active or any(self.processing.values()):
            QMessageBox.information(
                self,
                "Extração em andamento",
                "Aguarde ou pare a extração antes de registrar a data e arquivar os PDFs.",
            )
            return

        rpi_match = re.search(r"RPI_\d{4}", self.process_workspace.name, re.IGNORECASE)
        if not rpi_match:
            QMessageBox.warning(
                self,
                "Identificador RPI não encontrado",
                "O nome da pasta de trabalho precisa conter RPI_ seguido de quatro dígitos.",
            )
            return

        self._service_filter_mode = "332"

        try:
            pdf_folder = self.process_workspace / "pdfs"
            if not pdf_folder.exists():
                pdf_folder.mkdir(parents=True)
            stamp = datetime.now().strftime("%Y-%m-%d")
            suffix_by_filter = {
                "padrao": "peticoes",
                "logos": "peticoes",
                "332": "oposicoes",
            }
            service_suffix = suffix_by_filter.get(
                self._service_filter_mode, "peticoes"
            )
            archive_base = (
                f"pdfs_{rpi_match.group(0).upper()}_{stamp}_{service_suffix}"
            )
            archived_folder = self.process_workspace / archive_base
            suffix = 2
            while archived_folder.exists():
                archived_folder = self.process_workspace / f"{archive_base}_{suffix}"
                suffix += 1

            pdf_folder.rename(archived_folder)
            pdf_folder.mkdir(parents=True, exist_ok=True)
            self._set_process_workspace(self.process_workspace)
            date_file = update_folder_date(
                self.process_workspace, Path(BASE_DIR) / "data"
            )
        except Exception as erro:
            QMessageBox.critical(
                self,
                "Erro ao registrar data",
                f"Não foi possível registrar a data da pesquisa.\n\n{erro}",
            )
            return

        self.log_new(f"📅 Data registrada em {date_file}")
        QMessageBox.information(
            self,
            "Pesquisa registrada",
            f"PDFs arquivados em:\n{archived_folder}\n\n"
            f"Data atualizada em:\n{date_file}",
        )
        self._alerted_due_folders.discard(self.process_workspace.name)

    def record_workspace_research(self):
        if self._workspace_category() == "oposicao":
            return
        if self.loop_active or any(self.processing.values()):
            QMessageBox.information(
                self, "Extração em andamento",
                "Aguarde ou pare a extração antes de registrar e arquivar os PDFs.",
            )
            return

        category = self._workspace_category()
        suffix = "prorrogacao" if category == "prorrogacao" else "petições"
        source_names = [
            Path(getattr(self, "current_process_file", "")).stem,
            *reversed(self.process_workspace.parts),
        ]
        rpi_match = next(
            (match for name in source_names
             if (match := re.search(r"RPI[_\s-]*(\d{4})", name, re.IGNORECASE))),
            None,
        )
        if not rpi_match:
            QMessageBox.warning(
                self, "Identificador RPI não encontrado",
                "O nome da lista ou da pasta de trabalho precisa conter RPI e os quatro dígitos.",
            )
            return
        rpi_part = f"RPI_{rpi_match.group(1)}"
        pdf_folder = self.process_workspace / "pdfs"
        if not pdf_folder.exists():
            QMessageBox.warning(self, "Pasta PDFs não encontrada", str(pdf_folder))
            return
        archive = self.process_workspace / f"pdfs_{rpi_part}_{suffix}"
        counter = 2
        while archive.exists():
            archive = self.process_workspace / f"pdfs_{rpi_part}_{suffix}_{counter}"
            counter += 1
        try:
            pdf_folder.rename(archive)
            pdf_folder.mkdir(parents=True, exist_ok=True)
            self._set_process_workspace(self.process_workspace)
        except Exception as erro:
            QMessageBox.critical(
                self, "Erro ao registrar pesquisa",
                f"Não foi possível arquivar os PDFs.\n\n{erro}",
            )
            return
        self.log_new(f"📁 Pesquisa registrada em {archive}")
        QMessageBox.information(self, "Pesquisa registrada", f"PDFs arquivados em:\n{archive}")

    def _setup_research_date_alerts(self):
        self.data_directory = Path(BASE_DIR) / "data"
        self.data_directory.mkdir(parents=True, exist_ok=True)
        self.interval_file = CONFIG_LOG_DIR / "intervalo_dias.txt"
        try:
            saved_interval = self.interval_file.read_text(encoding="utf-8").strip()
            parts = saved_interval.replace("\t", " ").split()
            self.research_interval_value = max(1, int(parts[0]))
            self.research_interval_unit = parts[1].casefold() if len(parts) > 1 else "dias"
            if self.research_interval_unit not in {"dias", "minutos"}:
                self.research_interval_unit = "dias"
        except (OSError, ValueError):
            self.research_interval_value = 30
            self.research_interval_unit = "dias"
        self.btn_research_interval.setText(
            f"⏰ Intervalo de alerta: {self.research_interval_value} "
            f"{self.research_interval_unit}"
        )

    def configure_research_interval(self):
        unit, accepted = QInputDialog.getItem(
            self,
            "Intervalo para nova pesquisa",
            "Unidade do intervalo:",
            ["dias", "minutos"],
            0 if self.research_interval_unit == "dias" else 1,
            False,
        )
        if not accepted:
            return
        value, accepted = QInputDialog.getInt(
            self,
            "Intervalo para nova pesquisa",
            f"Avisar após quantos {unit} sem pesquisar cada pasta?",
            self.research_interval_value,
            1,
            3650 if unit == "dias" else 10080,
        )
        if not accepted:
            return
        self.research_interval_value = value
        self.research_interval_unit = unit
        self.interval_file.write_text(f"{value}\t{unit}", encoding="utf-8")
        self.btn_research_interval.setText(f"⏰ Intervalo de alerta: {value} {unit}")

    def start_date_monitor(self):
        try:
            command = [sys.executable, "--monitor-datas"]
            if not getattr(sys, "frozen", False):
                command = [sys.executable, str(Path(BASE_DIR) / "main.py"), "--monitor-datas"]
            subprocess.Popen(
                command,
                cwd=str(BASE_DIR),
                creationflags=0x00000008 | 0x00000200,
                close_fds=True,
            )
            QMessageBox.information(
                self,
                "Monitor de datas ativado",
                "O monitor está rodando em segundo plano. Ele continuará ativo "
                "depois que você fechar este aplicativo.",
            )
        except Exception as erro:
            QMessageBox.critical(
                self,
                "Erro ao ativar monitor",
                f"Não foi possível iniciar o monitor de datas.\n\n{erro}",
            )

    def abrir_renomear_pdfs(self):
        processo = getattr(self, "_processo_renomear_pdfs", None)
        if processo and processo.state() != QProcess.NotRunning:
            return

        processo = QProcess(self)
        processo.setWorkingDirectory(str(BASE_DIR))
        processo.finished.connect(self._renomeador_pdfs_finalizado)
        processo.errorOccurred.connect(self._erro_ao_abrir_renomeador)
        self._processo_renomear_pdfs = processo
        argumentos = ["--renomear-pdfs", "--workspace", str(self.process_workspace)]
        if not getattr(sys, "frozen", False):
            argumentos.insert(0, str(BASE_DIR / "main.py"))
        programa = sys.executable
        processo.start(programa, argumentos)

    def _renomeador_pdfs_finalizado(self, *_):
        self.completed_processes.clear()
        self._load_completed_processes()
        caminho = getattr(self, "current_process_file", None)
        if caminho and self.completed_processes:
            try:
                removidos = remove_processes_from_file(
                    caminho, self.completed_processes
                )
                self.log_new(
                    f"🧹 {removidos} processo(s) já baixado(s) removido(s) "
                    f"da lista {Path(caminho).name}."
                )
            except Exception as erro:
                self.log_new(
                    f"❌ Não foi possível remover os processos baixados da "
                    f"planilha: {erro}"
                )
                QMessageBox.warning(
                    self,
                    "Não foi possível atualizar a lista",
                    "Feche a planilha se ela estiver aberta e execute a "
                    f"renomeação novamente.\n\nDetalhes: {erro}",
                )
        self.update_process_list(caminho)
        self.log_new(
            "📋 Lista atualizada após o fechamento do renomeador de PDFs."
        )

    def _erro_ao_abrir_renomeador(self, erro):
        processo = getattr(self, "_processo_renomear_pdfs", None)
        if processo and processo.error() == QProcess.FailedToStart:
            QMessageBox.critical(
                self,
                "Erro ao abrir renomeador",
                processo.errorString(),
            )

    def _log_ui(self, message):
        timestamp = QDateTime.currentDateTime().toString("HH:mm:ss")
        text = str(message)
        display_text = text if len(text) <= 160 else text[:157].rstrip() + "..."
        self.console_log.append(f"[{timestamp}] {display_text}")
        self.label_status.setText(f"Status: {display_text}")

    def _start_ip_monitor(self):
        self.ip_signal.connect(self.label_ip.setText)
        self._ip_check_in_progress = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_ip)
        self.timer.start(5000)
        self.update_ip()

    def update_ip(self):
        if self._ip_check_in_progress:
            return
        self._ip_check_in_progress = True

        def worker():
            try:
                ip = self.vpn.current_ip()
            finally:
                self._ip_check_in_progress = False
            self.ip_signal.emit(f"🌍 IP: {ip}")

        threading.Thread(target=worker, daemon=True).start()

    def switch_browser(self, text):
        from core.selenium_controller import SeleniumController

        browser_map = {
            "Edge": "edge",
            "Chrome": "chrome",
            "Brave": "brave",
        }
        SeleniumController.BROWSER = browser_map.get(text, "edge")
        self.log(
            f"🌐 Selected browser: {text} — will take effect after reopening browsers"
        )

    def get_reload_interval(self) -> int:
        return getattr(self, "_reload_interval", 3)

    def _on_reload_interval_changed(self, text):
        try:
            self._reload_interval = int(text)
        except ValueError:
            self._reload_interval = 3

    def _on_wait_factor_changed(self, text):
        try:
            set_wait_factor(float(text))
            self.log_new(f"🔎 Wait factor set to {text}")
        except ValueError as e:
            self.log_new(f"⚠️ Invalid wait factor ({text}): {e}")

    def _on_worker_count_changed(self, text):
        try:
            self._worker_count = int(text)
        except ValueError:
            self._worker_count = 3
        self._update_worker4_visibility()

    def _update_worker4_visibility(self):
        if hasattr(self, "widget_login_4"):
            self.widget_login_4.setVisible(self._worker_count >= 4)

    def switch_vpn(self):
        self.log_new("BUTTON CLICKED")
        self.label_ip.setText("🔄 Switching VPN...")
        ip = self.vpn.connect()
        self.label_ip.setText(f"🌍 IP: {ip}")

    def on_user_selected(self, index, worker_id=1):
        suffix = "" if worker_id == 1 else f"_{worker_id}"
        user_input = getattr(self, f"user_input{suffix}")
        password_input = getattr(self, f"password_input{suffix}")
        if index <= 0 or index > len(self.users):
            user_input.clear()
            password_input.clear()
            return
        user = self.users[index - 1]
        user_input.setText(user["user"])
        password_input.setText(user["password"])

    def stop_processing(self):
        if not self.loop_active:
            return
        self.loop_active = False
        self.processing = {1: False, 2: False, 3: False, 4: False}
        self.log("🛑 Processing stopped by the user.")
        self.label_status.setText("Status: stopped")
        self.process_list.setEnabled(True)

    def _load_completed_processes(self):
        if not os.path.exists(self.completed_processes_file):
            return
        with open(self.completed_processes_file, "r", encoding="utf-8") as f:
            for row in f:
                number = row.strip()
                if number:
                    self.completed_processes.add(number)

    from collections import deque

    def choose_service_filter(self):
        filters = {
            "PADRÃO (389/394)": "padrao",
            "LOGOS (389/394 com bloqueadores)": "logos",
            "SERVIÇO 332": "332",
        }
        labels = list(filters)
        current = next(
            (i for i, label in enumerate(labels)
             if filters[label] == self._service_filter_mode),
            0,
        )
        selected, accepted = QInputDialog.getItem(
            self, "Escolher filtro de serviço",
            "Selecione o filtro de serviço:", labels, current, False,
        )
        if not accepted:
            return False
        self._service_filter_mode = filters[selected]
        self._refresh_logos_filter_button()
        self.log(f"🔎 Filtro selecionado: {selected}")
        return True

    def start_batch_processing(self):
        active_workers = list(range(1, self._worker_count + 1))

        if not all(hasattr(self, f"driver{i}") for i in active_workers):
            self.ui_warning(
                "Chrome not started",
                f"Open the {len(active_workers)} Chrome(s) before starting extraction.",
            )
            self.log_new("⚠️ Attempted to start batch without open Chrome instances.")
            return

        if not self.processes:
            self.ui_warning("Warning", "No processes loaded.")
            return

        if self._workspace_category():
            self._apply_workspace_category()
            self.log(f"🔎 Filtro detectado pela pasta: {self._service_filter_mode}")
        elif not self.choose_service_filter():
            return

        self.loop_active = True
        self.process_list.setEnabled(False)

        self.process_queues = {wid: deque() for wid in active_workers}

        for i, p in enumerate(self.processes):
            wid = active_workers[i % len(active_workers)]
            self.process_queues[wid].append(p)

        self.total_processes = len(self.processes)
        self.extracted_processes = 0
        self._update_ui_counter()

        self.log_new(
            f"🚀 Starting batch processing ({len(active_workers)} Chrome(s))..."
        )

        for wid in active_workers:
            self._process_next(wid)

    def load_users_from_excel(self):
        self.users = []

        path = CREDENTIALS_DIR / "credenciais.xlsx"
        if not path.exists():
            self.log_new("⚠️ File credenciais.xlsx not found.")
            return

        wb = load_workbook(path, data_only=True)
        ws = wb.active

        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or not row[0] or not row[1]:
                continue
            self.users.append(
                {"user": str(row[0]).strip(), "password": str(row[1]).strip()}
            )

    def ui_warning(self, title, msg):
        QTimer.singleShot(0, lambda: QMessageBox.warning(self, title, msg))

    def ui_error(self, title, msg):
        QTimer.singleShot(0, lambda: QMessageBox.critical(self, title, msg))

    _ERROR_MARKERS = ("❌", "💥", "Traceback", "Failure")
    _WARNING_MARKERS = ("⚠️", "⛔")
    _INFO_MARKERS = (
        "🚀 Starting",
        "🏁",
        "🛑",
        "🧹",
        "▶️",
        "♻️",
        "🔎",
        "RAM:",
        "Chrome(s)",
    )
    _UI_MARKERS = ("🚀 Starting", "🛑", "🧹", "▶️", "♻️", "Chrome(s)")

    def _log_level(self, text):
        if any(m in text for m in self._ERROR_MARKERS):
            return logging.ERROR
        if any(m in text for m in self._WARNING_MARKERS):
            return logging.WARNING
        if any(m in text for m in self._INFO_MARKERS):
            return logging.INFO
        return logging.DEBUG

    def log(self, message):
        text = str(message)
        level = self._log_level(text)
        logger.log(level, text)
        self._queue_ui_log(text)

    def log_new(self, message):
        text = str(message)
        logger.log(self._log_level(text), text)
        self._queue_ui_log(text)

    def _queue_ui_log(self, text):
        # Some startup messages are produced before the log panel exists.
        if hasattr(self, "console_log"):
            self.log_signal.emit(text)
        else:
            self._pending_ui_logs.append(text)

    def start_selenium(self):
        if getattr(self, "_starting_selenium", False):
            return
        self._starting_selenium = True
        self.btn_start.setEnabled(False)

        active_workers = list(range(1, self._worker_count + 1))
        self.log(f"Starting {len(active_workers)} independent Chrome instance(s)...")

        def worker():
            try:
                for wid in (1, 2, 3, 4):
                    old_selenium = getattr(self, f"selenium{wid}", None)
                    old_driver = getattr(self, f"driver{wid}", None)
                    if old_selenium and old_driver:
                        old_selenium.stop()

                time.sleep(3)

                new_selenium_drivers = []

                for wid in active_workers:
                    new_selenium = SeleniumController()
                    new_selenium.worker_id = wid
                    new_selenium.download_dir = self.download_dirs[wid]
                    new_driver = new_selenium.start()
                    new_driver.get(URL_INPI)

                    setattr(self, f"selenium{wid}", new_selenium)
                    setattr(self, f"driver{wid}", new_driver)
                    new_selenium_drivers.append(new_selenium)

                if self._tab_monitor_enabled:
                    for selenium in new_selenium_drivers:
                        selenium.tab_monitor_active = True
                        selenium.start_tab_monitor()

                self.log_new(
                    f"✅ {len(active_workers)} Chrome(s) started successfully"
                )

                self.start_auto_solver()
                self._last_solver_click = 0
                self.start_captcha_monitor()

                self.selenium_ready_signal.emit(True, "")

            except Exception as e:
                logger.exception("Error during processing")
                self.selenium_ready_signal.emit(False, str(e))

            finally:
                self._starting_selenium = False

        threading.Thread(target=worker, daemon=True).start()

    def _on_selenium_ready(self, success, error):
        self.btn_start.setEnabled(True)
        if not success:
            QMessageBox.critical(self, "Error", error)

        if success and self._resetting_profiles:
            self._resume_after_profile_reset()

    def reset_browser_profiles(self):

        confirm = QMessageBox.question(
            self,
            "Reset Chrome profiles",
            "This will clear cookies/cache/history/session for all Chrome "
            "profiles used by the program (profile_1, profile_2, etc.), "
            "preserving manually installed extensions.\n\n"
            "⚠️ Close all Chrome windows opened by the program before "
            "continuing — with the browser open, the reset may fail for "
            "some files.\n\n"
            "Do you want to continue?",
            QMessageBox.Yes | QMessageBox.No,
        )

        if confirm != QMessageBox.Yes:
            return

        total_reset_profiles = self._reset_profiles_core()

        if not total_reset_profiles:
            self.log_new("⚠️ No profiles found to reset")
            QMessageBox.information(
                self,
                "Reset profiles",
                "No profiles found (no browser has been opened by the program yet).",
            )
            return

        QMessageBox.information(
            self,
            "Completed",
            f"{len(total_reset_profiles)} profile(s) reset:\n"
            + "\n".join(total_reset_profiles),
        )

    def _reset_profiles_core(self, browsers=None):
        from core.perfil_manager import reset_all_profiles
        from config.paths import PROFILE_PATH

        if browsers is None:
            if PROFILE_PATH.exists():
                browsers = sorted(
                    p.name for p in PROFILE_PATH.iterdir() if p.is_dir()
                )
            else:
                browsers = []

        total_reset_profiles = []

        for browser in browsers:
            for name in reset_all_profiles(browser):
                identifier = f"{browser}/{name}"
                total_reset_profiles.append(identifier)
                self.log_new(f"🧹 Profile reset: {identifier}")

        return total_reset_profiles

    def _count_download_for_reset(self):
        with self._reset_counter_lock:
            self._downloads_since_reset += 1

    def _check_pending_reset(self):

        if self._auto_reset_in_progress:
            return
        if any(self.processing.get(w) for w in range(1, self._worker_count + 1)):
            return
        self._auto_reset_in_progress = True
        self.log("🧹 Idle workers — resetting profiles and reopening browsers...")
        threading.Thread(
            target=self._auto_profile_reset_thread, daemon=True
        ).start()

    def _auto_profile_reset_thread(self):
        try:
            for wid in (1, 2, 3, 4):
                selenium = getattr(self, f"selenium{wid}", None)
                if selenium:
                    try:
                        selenium.stop()
                    except Exception as e:
                        self.log_new(f"⚠️ error closing browser {wid}: {e}")
                setattr(self, f"selenium{wid}", None)
                setattr(self, f"driver{wid}", None)

            time.sleep(3)

            reset_profiles = self._reset_profiles_core([SeleniumController.BROWSER])
            self.log(f"🧹 {len(reset_profiles)} profile(s) reset")
        except Exception:
            logger.exception("Error during automatic profile reset")
            self.log("❌ Error during automatic profile reset — see the log")
        finally:
            self.profiles_reset_signal.emit()

    def _on_profiles_reset(self):
        self._auto_reset_in_progress = False
        self.start_selenium()

    def _resume_after_profile_reset(self):
        self._resetting_profiles = False
        self._downloads_since_reset = 0
        if not self.loop_active:
            return
        self.log("▶️ Browsers reopened — resuming workers")
        for wid in range(1, self._worker_count + 1):
            self._process_next(wid)

    def _current_user(self, worker_id):
        if worker_id == 1:
            return self.user_input
        elif worker_id == 2:
            return self.user_input_2
        elif worker_id == 3:
            return self.user_input_3
        elif worker_id == 4:
            return self.user_input_4
        return None

    def _current_password(self, worker_id):
        if worker_id == 1:
            return self.password_input
        elif worker_id == 2:
            return self.password_input_2
        elif worker_id == 3:
            return self.password_input_3
        elif worker_id == 4:
            return self.password_input_4
        return None

    def ui_toast(self, message, duration=2000):
        QTimer.singleShot(0, lambda m=message, t=duration: show_toast(m, t))

    def _selenium_by_worker(self, worker_id):
        if worker_id == 1:
            return self.selenium1
        elif worker_id == 2:
            return self.selenium2
        elif worker_id == 3:
            return self.selenium3
        elif worker_id == 4:
            return self.selenium4
        else:
            raise ValueError("Invalid worker")

    def _worker_id_by_driver(self, driver):
        for wid in range(1, self._worker_count + 1):
            if getattr(self, f"driver{wid}", None) is driver:
                return wid
        return None

    def get_timeout(self) -> int:
        return getattr(self, "_captcha_timeout", 120)

    def _on_timeout_changed(self, text):
        try:
            self._captcha_timeout = int(text)
        except ValueError:
            pass

    def _refresh_logos_filter_button(self):
        labels = {
            "padrao": "🔍 Filtro: PADRÃO (389/394)",
            "logos": "🔍 Filtro: LOGOS (389/394 com bloqueadores)",
            "332": "🔍 Filtro: SERVIÇO 332",
        }
        self.btn_logos_filter.setChecked(self._service_filter_mode != "padrao")
        self.btn_logos_filter.setText(labels[self._service_filter_mode])

    def toggle_logos_filter(self):
        modes = ("padrao", "logos", "332")
        current = modes.index(self._service_filter_mode)
        self._service_filter_mode = modes[(current + 1) % len(modes)]

        self._refresh_logos_filter_button()

        messages = {
            "padrao": "🔎 Filtro: PADRÃO (possui_servico_389_ou_394)",
            "logos": "🔎 Filtro: LOGOS (possui_servico_389_ou_394_logos)",
            "332": "🔎 Filtro: SERVIÇO 332 (possui_servico_332)",
        }
        self.log(messages[self._service_filter_mode])

    def _update_ui_counter(self):
        text = (
            f"Processes extracted: {self.extracted_processes} / {self.total_processes}"
        )
        self.counter_label.setText(text)

    def load_window_position(self):
        file = SETTINGS_DIR / "window_pos.txt"
        if os.path.exists(file):
            try:
                with open(file, "r") as f:
                    x, y = map(int, f.read().split(","))
                self.move(x, y)
            except Exception as e:
                logger.exception(f"Error during processing  {e}")
                self.log_new(f"⚠️ Could not restore window position: {e}")

    def save_window_position(self):
        try:
            with open(SETTINGS_DIR / "window_pos.txt", "w") as f:
                f.write(f"{self.x()},{self.y()}")
        except Exception as e:
            logger.exception(f"Error during processing: {e}")
            self.log_new(f"⚠️ Could not save window position: {e}")

    def save_settings(self):
        try:
            with open(SETTINGS_DIR / "config_ui.txt", "w", encoding="utf-8") as f:
                f.write(f"{self.user_combo.currentIndex()}\n")
                f.write(f"{self.user_combo_2.currentIndex()}\n")
                f.write(f"{self.user_combo_3.currentIndex()}\n")
                f.write(f"{self.combo_timeout.currentText()}\n")
                f.write(f"{self.reload_interval_combo.currentText()}\n")
                f.write(f"{self.browser_combo.currentText()}\n")
                f.write(f"{self.user_combo_4.currentIndex()}\n")
                f.write(f"{self.worker_count_combo.currentText()}\n")
                f.write(f"{self.wait_factor_combo.currentText()}\n")
                f.write(f"{self._service_filter_mode}\n")
        except Exception as e:
            self.log_new(f"⚠️ Could not save settings: {e}")

    def load_settings(self):
        try:
            if not (SETTINGS_DIR / "config_ui.txt").exists():
                return

            with open(SETTINGS_DIR / "config_ui.txt", "r", encoding="utf-8") as f:
                lines = [x.strip() for x in f.readlines()]

            if len(lines) >= 6:
                self.user_combo.setCurrentIndex(int(lines[0]))
                self.user_combo_2.setCurrentIndex(int(lines[1]))
                self.user_combo_3.setCurrentIndex(int(lines[2]))
                self.combo_timeout.setCurrentText(lines[3])
                self.reload_interval_combo.setCurrentText(lines[4])
                self.browser_combo.setCurrentText(lines[5])
                for worker_id in range(1, 4):
                    combo = getattr(self, "user_combo" if worker_id == 1 else f"user_combo_{worker_id}")
                    self.on_user_selected(combo.currentIndex(), worker_id)

            if len(lines) >= 8:
                self.user_combo_4.setCurrentIndex(int(lines[6]))
                self.worker_count_combo.setCurrentText(lines[7])
                self.on_user_selected(self.user_combo_4.currentIndex(), 4)

            if len(lines) >= 9:
                try:
                    float(lines[8])
                    if self.wait_factor_combo.findText(lines[8]) < 0:
                        self.wait_factor_combo.addItem(lines[8])
                    self.wait_factor_combo.setCurrentText(lines[8])
                except ValueError:
                    pass

            if len(lines) >= 10:
                saved_mode = lines[9]

                # Compatibilidade com configurações antigas: 0 = padrão, 1 = LOGOS.
                self._service_filter_mode = {
                    "0": "padrao",
                    "1": "logos",
                }.get(saved_mode, saved_mode)

                if self._service_filter_mode not in ("padrao", "logos", "332"):
                    self._service_filter_mode = "padrao"

                self._refresh_logos_filter_button()

        except Exception as e:
            self.log_new(f"⚠️ Could not load settings: {e}")

    def closeEvent(self, event):
        try:
            import pyautogui

            logger.error(
                "🔎 closeEvent — spontaneous=%s (True = request from outside the code: "
                "click on X/Alt+F4/Windows; False = some close()/quit() in code)",
                event.spontaneous(),
            )
            logger.error("🔎 mouse position on close: %s", pyautogui.position())
            logger.error("🔎 stack:\n%s", "".join(traceback.format_stack()))
        except Exception:
            pass

        self.save_window_position()
        self.save_settings()
        try:
            for wid in (1, 2, 3, 4):
                selenium = getattr(self, f"selenium{wid}", None)
                if selenium:
                    selenium.stop()
        except Exception:
            logger.exception("Error during processing")
            pass
        event.accept()

    def toggle_tab_monitor(self):
        active = self.btn_tab_monitor.isChecked()
        self._tab_monitor_enabled = active
        self.btn_tab_monitor.setText(
            "🧠 Tab monitor: ON" if active else "🧠 Tab monitor: OFF"
        )
        self.log("🟢 Monitor ENABLED" if active else "🔴 Monitor DISABLED")
        for attr in ("selenium1", "selenium2", "selenium3", "selenium4"):
            selenium = getattr(self, attr, None)
            if not selenium:
                continue
            if active:
                selenium.tab_monitor_active = True
                selenium.start_tab_monitor()
            else:
                selenium.tab_monitor_active = False


if __name__ == "__main__":
    import sys

    app = QApplication(sys.argv)
    w = MainApp()
    w.show()
    sys.exit(app.exec_())
