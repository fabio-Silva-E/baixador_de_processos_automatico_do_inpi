import os
import shutil
import time
from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import QTimer, QDateTime

from config.paths import DOWNLOAD_DIR, BASE_DIR


def _rename_pdf_for_process(self, worker_id, pdf_path):
    print(f"📄 RENAMING worker {worker_id}")
    print("DEBUG RENAME")
    print("worker:", worker_id)
    print("number:", self.current_number.get(worker_id))
    print("path:", pdf_path)
    try:
        number = self.current_number.get(worker_id)
        if not number:
            self.log_new(
                f"⚠️ Worker {worker_id} — Current process not set to rename PDF."
            )
            return

        safe_name = "".join(c for c in str(number) if c.isalnum())
        worker_folder = Path(self.download_dirs[worker_id])
        worker_folder.mkdir(parents=True, exist_ok=True)

        new_name = f"{safe_name}.pdf"
        new_path = worker_folder / new_name

        if new_path.exists():
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            new_path = worker_folder / f"{safe_name}_{ts}.pdf"

        pdf_path = Path(pdf_path)
        shutil.move(str(pdf_path), str(new_path))

        self.log_new(f"📄 Worker {worker_id} — PDF renamed to: {new_path.name}")

        if new_path.exists():
            self._register_completed_process(number)

            self.attempts_per_process.pop(number, None)

            try:
                self.log_new(
                    f"🧹 Worker {worker_id} — clearing download history..."
                )
                selenium = self._selenium_by_worker(worker_id)
                selenium.clear_download_history()
                self.log_new(
                    f"✅ Worker {worker_id} — download history cleared successfully"
                )
            except Exception as e:
                self.log_new(
                    f"⚠️ Worker {worker_id} — Error clearing download history: {e}"
                )

            try:
                self.log_new(
                    f"🧹 Worker {worker_id} — clearing browsing history..."
                )
                selenium = self._selenium_by_worker(worker_id)
                selenium.clear_browsing_history()
                self.log_new(
                    f"✅ Worker {worker_id} — browsing history cleared successfully"
                )
            except Exception as e:
                self.log_new(
                    f"⚠️ Worker {worker_id} — Error clearing browsing history: {e}"
                )

        else:
            self.log_new(
                f"⚠️ Worker {worker_id} — PDF not found after renaming; process NOT registered."
            )

    except Exception as e:
        self.log_new(f"❌ Worker {worker_id} — Error renaming PDF: {e}")


def _pdf_downloaded_successfully(self, worker_id, final_path):
    pdf_path = os.path.abspath(final_path)
    self.log(f"📥 Worker {worker_id} — PDF saved: {pdf_path}")
    QTimer.singleShot(0, lambda: self._finish_current_process(worker_id))


def wait_for_download(self, worker_id, timeout=120, previous_files=None):

    folder = Path(self.download_dirs[worker_id])

    self.log_new(f"⏳ Worker {worker_id} waiting for download...")

    start_time = time.time()

    if previous_files is not None:
        initial_files = set(previous_files)
    else:
        initial_files = {f.name for f in folder.glob("*")}

    while time.time() - start_time < timeout:

        pdf_files = list(folder.glob("*.pdf"))

        for file in pdf_files:

            if file.name in initial_files:
                continue

            if Path(str(file) + ".crdownload").exists():
                continue

            size1 = file.stat().st_size

            time.sleep(1)

            size2 = file.stat().st_size

            if size1 != size2:
                continue

            self.log_new(
                f"✅ Worker {worker_id} download completed: " f"{file.name}"
            )

            return str(file)

        time.sleep(1)

    self.log_new(f"⌛ Worker {worker_id} download timed out")

    return None
