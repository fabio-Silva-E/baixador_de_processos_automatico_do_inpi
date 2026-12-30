from pathlib import Path
import csv

from selenium.common import (
    NoSuchElementException,
    UnexpectedAlertPresentException,
    TimeoutException,
)
from selenium.webdriver.support import expected_conditions as EC
import threading
import time
from PyQt5.QtCore import QTimer
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from openpyxl import Workbook, load_workbook
from config.settings import (
    WAIT_MEDIUM,
    TARGET_URL,
    WAIT_FACTOR,
    DELAY_SCREEN,
    DELAY_ACTION,
    DELAY_POPUP,
    DELAY_RETRY,
    pause,
    ms,
)


INPI_PROBE_URL = "https://busca.inpi.gov.br/pePI/"
MAX_NETWORK_WAIT_S = 600
MAX_NETWORK_DROPS_PER_PROCESS = 5

NETWORK_ERROR_SIGNALS = (
    "net::err_connection_reset",
    "net::err_connection_closed",
    "net::err_connection_timed_out",
    "net::err_connection_refused",
    "net::err_connection_aborted",
    "net::err_internet_disconnected",
    "net::err_name_not_resolved",
    "net::err_network_changed",
    "net::err_timed_out",
    "net::err_address_unreachable",
    "net::err_proxy_connection_failed",
    "net::err_tunnel_connection_failed",
    "net::err_empty_response",
)

DEAD_SESSION_SIGNALS = (
    "invalid session id",
    "session deleted",
    "session not created",
    "chrome not reachable",
    "disconnected: not connected to devtools",
    "target window already closed",
    "no such window",
    "chrome crashed",
)

AMBIGUOUS_SESSION_SIGNALS = (
    "connection refused",
    "read timed out",
    "timed out",
    "connection aborted",
    "remote end closed connection",
    "max retries exceeded",
)


def _is_browser_session_alive(driver, timeout=8):

    result = {"ok": False}

    def _check():
        try:
            driver.current_url
            result["ok"] = True
        except Exception:
            pass

    t = threading.Thread(target=_check, daemon=True)
    t.start()
    t.join(timeout)
    return result["ok"]


def _is_inpi_accessible(timeout=8):

    try:
        import requests
        import urllib3

        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        requests.get(INPI_PROBE_URL, timeout=timeout, verify=False)
        return True
    except Exception:
        return False


def _wait_for_inpi_connection(self, max_wait=MAX_NETWORK_WAIT_S):

    start_time = time.time()
    interval = 5
    while time.time() - start_time < max_wait:
        if not getattr(self, "loop_active", True):
            return False
        if _is_inpi_accessible():
            return True
        for _ in range(interval):
            if not getattr(self, "loop_active", True):
                return False
            time.sleep(1)
        interval = min(interval * 2, 60)
    return False


def _handle_network_drop(self, worker_id, error):

    number = self.current_number.get(worker_id)
    if not number:
        return False

    network_drops = getattr(self, "_network_drops_per_process", None)
    if network_drops is None:
        network_drops = self._network_drops_per_process = {}

    if network_drops.get(number, 0) >= MAX_NETWORK_DROPS_PER_PROCESS:
        self.log_new(
            f"⚠️ Worker {worker_id}: process {number} already waited for the network "
            f"{MAX_NETWORK_DROPS_PER_PROCESS} times — continuing with normal retry"
        )
        return False
    network_drops[number] = network_drops.get(number, 0) + 1

    summary = str(error).replace("\n", " ")[:120]
    self.log_new(
        f"⚠️ Worker {worker_id}: network failure on process {number} ({summary}) — "
        f"waiting for INPI to respond, without restarting the browser"
    )

    if not _wait_for_inpi_connection(self):
        self.log_new(
            f"⚠️ Worker {worker_id}: connection to INPI did not return (or "
            f"processing was stopped)"
        )
        return False

    self.log_new(
        f"⚠️ Worker {worker_id}: connection restored — retrying {number}"
    )
    self._retry_current_process(
        worker_id, str(error), requeue=True, consume_attempt=False
    )
    return True


def try_click_pdf_button(self, driver, worker_id, number):

    try:

        self.log(f"📄 Worker {worker_id} searching for PDF")

        element = WebDriverWait(driver, 20 * WAIT_FACTOR).until(
            EC.element_to_be_clickable(
                (
                    By.XPATH,
                    "//div[@id='389' or @id='394']/ancestor::tr//img[contains(@class,'salvaDocumento')]",
                )
            )
        )

        if not element:

            self.log(f"❌ Worker {worker_id} PDF not found")

            return None

        pause(DELAY_ACTION)

        element.click()

        self.log(f"🖱 Worker {worker_id} clicked PDF")

        WebDriverWait(driver, WAIT_MEDIUM).until(
            EC.presence_of_element_located((By.ID, "janelaModalCaptchaDownload"))
        )

        self.log(f"🧩 Worker {worker_id} captcha opened")

        pause(DELAY_ACTION)

        return self.handle_captcha_modal(driver, worker_id)

    except Exception as e:

        self.log(f"❌ Worker {worker_id} PDF error: {e}")

        return None


def select_process(self, item):
    if self.processing:
        return
    number = item.text()
    self.process_entry.setText(number)
    self.log(f"📌 Selected process: {number}")


def _register_completed_process(self, number):
    if not number:
        self.log_new(
            "⚠️ Attempted to register a completed process with an invalid number."
        )
        return
    with open(self.completed_processes_file, "a", encoding="utf-8") as f:
        f.write(str(number) + "\n")
    self.completed_processes.add(number)


def update_process_list(self, file_path=None):
    if not file_path:
        file_path = getattr(self, "current_process_file", None)
    if not file_path:
        return
    try:
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        if file_path.suffix.casefold() == ".csv":
            with file_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
                sample = csv_file.read(4096)
                csv_file.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=";,\t,")
                except csv.Error:
                    dialect = csv.excel
                rows = list(csv.reader(csv_file, dialect))
            header = str(rows[0][0] if rows and rows[0] else "").strip().casefold()
            first_row = 1 if header in {"numero_processo", "processo"} else 0
            values = (row[0] if row else None for row in rows[first_row:])
        else:
            wb = load_workbook(file_path, data_only=True, read_only=True)
            ws = wb.active
            header = ws["A1"].value
            first_row = 2 if str(header or "").strip().casefold() in {"numero_processo", "processo"} else 1
            values = (row[0] for row in ws.iter_rows(min_row=first_row, max_col=1, values_only=True))
        seen = set()
        processes = []
        for value in values:
            if value is None or not str(value).strip():
                continue
            number = str(value).strip()
            if number in seen or number in self.completed_processes:
                continue
            seen.add(number)
            processes.append(number)
        if file_path.suffix.casefold() != ".csv":
            wb.close()

        self.process_list.clear()
        self.processes = processes
        self.process_list.addItems(processes)
        self.current_process_file = file_path
        label = getattr(self, "label_process_file", None)
        if label:
            label.setText(f"Lista: {file_path.name} ({len(processes)} processos)")
        self.total_processes = len(self.processes)
        self._update_ui_counter()
        self.log(f"📄 {len(self.processes)} processes loaded from {file_path}.")
    except Exception as e:
        self.ui_error("Erro na planilha", f"Não foi possível carregar a lista de processos:\n{e}")
        self.log_new(f"Falha ao carregar a lista de processos: {e}")


def remove_processes_from_file(file_path, process_numbers):
    """Remove da lista os processos identificados nos PDFs renomeados."""
    file_path = Path(file_path)
    numbers = {str(number).strip() for number in process_numbers if str(number).strip()}
    if not numbers:
        return 0

    if file_path.suffix.casefold() == ".csv":
        with file_path.open("r", encoding="utf-8-sig", newline="") as source:
            sample = source.read(4096)
            source.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=";,\t,")
            except csv.Error:
                dialect = csv.excel
            rows = list(csv.reader(source, dialect))

        header = str(rows[0][0] if rows and rows[0] else "").strip().casefold()
        first_data_row = 1 if header in {"numero_processo", "processo"} else 0
        kept_rows = rows[:first_data_row]
        removed = 0
        for row in rows[first_data_row:]:
            value = row[0].strip() if row else ""
            if value in numbers:
                removed += 1
            else:
                kept_rows.append(row)

        with file_path.open("w", encoding="utf-8-sig", newline="") as destination:
            csv.writer(destination, dialect).writerows(kept_rows)
        return removed

    keep_vba = file_path.suffix.casefold() == ".xlsm"
    wb = load_workbook(file_path, keep_vba=keep_vba)
    try:
        ws = wb.active
        header = str(ws.cell(1, 1).value or "").strip().casefold()
        first_data_row = 2 if header in {"numero_processo", "processo"} else 1
        rows_to_remove = []
        for row in range(first_data_row, ws.max_row + 1):
            value = ws.cell(row, 1).value
            if value is None:
                continue
            number = str(int(value)) if isinstance(value, float) and value.is_integer() else str(value).strip()
            if number in numbers:
                rows_to_remove.append(row)
        for row in reversed(rows_to_remove):
            ws.delete_rows(row, 1)
        if rows_to_remove:
            wb.save(file_path)
        return len(rows_to_remove)
    finally:
        wb.close()

def possui_servico_332(self, driver) -> bool:
    servicos_bloqueadores = [
        "339"
    ]
    try:
        xpath_bloqueadores = (
                "//a[normalize-space()="
                + " or normalize-space()=".join(f"'{s}'" for s in servicos_bloqueadores)
                + "]"
        )

        driver.find_element(By.XPATH, xpath_bloqueadores)
        self.log("🚫 Serviço bloqueador encontrado")
        return False

    except NoSuchElementException:
        pass

    try:
        # Verifica se existe 332
        driver.find_element(
            By.XPATH, "//a[normalize-space()='332']"
        )
        self.log("📄 Serviço 332 detectado")
        return True

    except NoSuchElementException:
        self.log_new("📄 Serviço 332 NÃO encontrado")
        return False

def possui_servico_389_ou_394_logos(self, driver) -> bool:

    # Serviços que impedem o retorno True
    servicos_bloqueadores = [
        "161",
        "304",
        "414",
        "530",
        "301",
        "303",
        "305",
        "401",
        "507",
    ]

    try:
        # Verifica se existe algum serviço bloqueador
        xpath_bloqueadores = (
            "//a[normalize-space()="
            + " or normalize-space()=".join(f"'{s}'" for s in servicos_bloqueadores)
            + "]"
        )

        driver.find_element(By.XPATH, xpath_bloqueadores)
        self.log("🚫 Serviço bloqueador encontrado")
        return False

    except NoSuchElementException:
        pass

    try:
        # Verifica se existe 389 ou 394
        driver.find_element(
            By.XPATH, "//a[normalize-space()='389' or normalize-space()='394']"
        )
        self.log("📄 Serviço 389 ou 394 detectado")
        return True

    except NoSuchElementException:
        self.log_new("📄 Serviço 389/394 NÃO encontrado")
        return False


def possui_servico_389_ou_394(self, driver) -> bool:

   try:
       driver.find_element(
           By.XPATH,
           "//a[normalize-space()='389' or normalize-space()='394']"
       )
       self.log("📄 Service 389 or 394 detected")
       return True
   except NoSuchElementException:
       self.log_new("📄 Service 389/394 not found")
       return False


def _retry_current_process(
    self, worker_id, reason, requeue=False, consume_attempt=True
):

    if not hasattr(self, "_next_delay_ms"):
        self._next_delay_ms = {}

    number = self.current_number[worker_id]

    self.log_new(f"🔁 RETRY worker {worker_id} " f"process {number}")

    self.log_new(f"📌 Retry reason: {reason}")

    self.attempts_per_process.setdefault(number, 0)

    if consume_attempt:
        self.attempts_per_process[number] += 1

    self.log_new(f"📌 Current attempt: " f"{self.attempts_per_process[number]}")

    if (
        consume_attempt
        and self.attempts_per_process[number] >= self.MAX_ATTEMPTS
    ):

        self.log_new(f"❌ Process {number} exceeded attempts")

        self.current_number[worker_id] = None

        self.processing[worker_id] = False

        self.log_new(f"🔄 Calling next worker {worker_id}")

        self._next_delay_ms[worker_id] = 0

        return

    self.current_number[worker_id] = None

    self.processing[worker_id] = False

    if requeue and number:
        queue = getattr(self, "process_queues", {}).get(worker_id)
        if queue is not None:
            queue.appendleft(number)
            self.log_new(
                f"⚠️ Process {number} returned to the beginning of worker queue {worker_id}"
            )

    self.log_new(
        f"⏳ Worker {worker_id} will wait {DELAY_RETRY:g}s (x factor) before retry"
    )

    self._next_delay_ms[worker_id] = ms(DELAY_RETRY)


def open_process_details(self, driver, worker_id):
    try:

        number = self.current_number.get(worker_id)

        if not number:
            self.log_new(f"❌ Worker {worker_id} without number")
            return

        if number in self.completed_processes:
            self.log(f"⏭️ Worker {worker_id} process {number} already completed — skipping")
            return

        self.log_new(f"🚀 PIPELINE START worker {worker_id} | {number}")

        self.ensure_login(driver)

        pause(DELAY_SCREEN)

        driver.get(TARGET_URL)

        field = WebDriverWait(driver, 30 * WAIT_FACTOR).until(
            EC.visibility_of_element_located((By.NAME, "NumPedido"))
        )

        pause(DELAY_SCREEN)

        field.clear()
        pause(DELAY_ACTION)
        field.send_keys(number)
        pause(DELAY_ACTION)
        field.submit()

        pause(DELAY_SCREEN)

        try:
            link = WebDriverWait(driver, 20 * WAIT_FACTOR).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "a[href*='detail']"))
            )
        except TimeoutException:
            if "Nenhum resultado foi encontrado" in driver.page_source:
                self.log(
                    f"⏭️ Worker {worker_id} process {number} "
                    f"has no result on INPI — marking as completed"
                )
                self._register_completed_process(number)
                return
            raise

        pause(DELAY_ACTION)

        driver.execute_script("arguments[0].click();", link)

        WebDriverWait(driver, 20 * WAIT_FACTOR).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )

        pause(2)
        pause(DELAY_SCREEN)

        mode = getattr(self, "_service_filter_mode", "padrao")

        service_checks = {
            "padrao": self.possui_servico_389_ou_394,
            "logos": self.possui_servico_389_ou_394_logos,
            "332": self.possui_servico_332,
        }

        service_check = service_checks.get(
            mode,
            self.possui_servico_389_ou_394,
        )

        if not service_check(driver):
            self.log(f"⏭️ Worker {worker_id} without service")

            self._register_completed_process(number)

            return
        self.log(f"📂 Worker {worker_id} releasing petitions")

        selenium = self._selenium_by_worker(worker_id)

        selenium.block_tab_closing = True

        try:
            needs_popup = self.ensure_petition_access(driver)
            if needs_popup:
                pause(DELAY_POPUP)
                self.release_petition_access(driver)
            else:
                self.log(
                    f"⏭️ Worker {worker_id} without petition restriction — skipping popup"
                )
        finally:
            selenium.block_tab_closing = False

        self.log(f"✅ Worker {worker_id} petitions released")

        pause(2)
        pause(DELAY_SCREEN)
        pdf_path = self._pdf_flow(driver, worker_id, number)

        if not pdf_path:
            raise Exception("PDF not downloaded")

        self._rename_pdf_for_process(worker_id, pdf_path)

        self._count_download_for_reset()

    except Exception as e:

        import traceback

        self.log_new(traceback.format_exc())

        error_string = str(e).lower()

        network_problem = any(signal in error_string for signal in NETWORK_ERROR_SIGNALS)
        restart = False

        if not network_problem:
            if any(signal in error_string for signal in DEAD_SESSION_SIGNALS):
                restart = True
            elif any(signal in error_string for signal in AMBIGUOUS_SESSION_SIGNALS):
                if not _is_browser_session_alive(driver):
                    restart = True
                elif not _is_inpi_accessible():
                    network_problem = True

        if network_problem and _handle_network_drop(self, worker_id, e):
            return

        if restart:
            self.log_new(
                f"⚠️ 💀 Worker {worker_id}: dead browser session detected — restarting browser"
            )
            try:
                self.restart_worker_session(worker_id)
            except Exception as e2:
                self.log_new(
                    f"❌ Worker {worker_id}: failed to restart browser: {e2}"
                )
            self._retry_current_process(worker_id, str(e), requeue=True)
            return

        self._retry_current_process(worker_id, str(e))


def _pdf_flow(self, driver, worker_id, number):

    self.log(f"📥 Worker {worker_id} starting PDF flow")

    safe_name = "".join(c for c in str(number) if c.isalnum())
    worker_folder = Path(self.download_dirs[worker_id])
    existing_pdf = worker_folder / f"{safe_name}.pdf"
    if existing_pdf.exists():
        self.log(
            f"✅ Worker {worker_id} PDF already exists: {existing_pdf.name} — skipping download"
        )
        return str(existing_pdf)

    pdf_path = self.try_click_pdf_button(driver, worker_id, number)

    self.log(f"📥 Worker {worker_id} captcha return: {pdf_path}")

    if not pdf_path:

        self.log(f"❌ Worker {worker_id} PDF not found")

        return None

    pdf_path = Path(pdf_path)

    self.log(f"📄 Worker {worker_id} checking file: {pdf_path}")

    if not pdf_path.exists():

        self.log(f"❌ Worker {worker_id} file does not exist")

        return None

    self.log(f"✅ Worker {worker_id} PDF OK")

    return pdf_path
