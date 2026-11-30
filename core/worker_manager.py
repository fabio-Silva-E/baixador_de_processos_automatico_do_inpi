import traceback

from PyQt5.QtCore import QThread, pyqtSignal, QTimer

from config.settings import DELAY_BETWEEN_PROCESSES, ms


class SeleniumWorker(QThread):
    worker_finished = pyqtSignal(int)

    error = pyqtSignal(int, str)

    def __init__(self, app, worker_id):
        super().__init__()
        self.app = app
        self.worker_id = worker_id

    def run(self):
        try:
            print(f"THREAD START {self.worker_id}")

            driver = {
                1: getattr(self.app, "driver1", None),
                2: getattr(self.app, "driver2", None),
                3: getattr(self.app, "driver3", None),
                4: getattr(self.app, "driver4", None),
            }.get(self.worker_id)

            if driver is None:
                raise ValueError("Invalid driver")

            self.app.log(f"🚀 Worker {self.worker_id} starting")

            self.app.open_process_details(driver, self.worker_id)

            self.app.log(f"🏁 Worker {self.worker_id} finished")
            self.worker_finished.emit(self.worker_id)
        except Exception:
            import traceback

            print(traceback.format_exc())
            self.error.emit(self.worker_id, traceback.format_exc())


def _retire_worker(app, worker_id):

    workers = getattr(app, "_workers", None)
    if not workers:
        return

    worker = workers.pop(worker_id, None)
    if worker is None:
        return

    retired_workers = [
        w for w in getattr(app, "_retired_workers", []) if not w.isFinished()
    ]
    retired_workers.append(worker)
    app._retired_workers = retired_workers


def _process_next(self, worker_id):
    self.log_new(f"🟡 _process_next called for Worker {worker_id}")

    if self.processing.get(worker_id):
        self.log_new(f"⛔ Worker {worker_id} is already processing")
        return

    if (
        not self._resetting_profiles
        and self._downloads_since_reset >= self.DOWNLOAD_RESET_LIMIT
        and any(getattr(self, "process_queues", {}).values())
    ):
        self._resetting_profiles = True
        self.log(
            f"🧹 {self._downloads_since_reset} downloads — pausing to reset profiles"
        )

    if self._resetting_profiles:
        self._check_pending_reset()
        return

    queue = getattr(self, "process_queues", {}).get(worker_id)
    if queue is None:
        self.log_new(f"❌ Invalid worker: {worker_id}")
        return

    self.log_new(f"📦 Worker {worker_id} remaining queue: {len(queue)}")

    if not queue:
        self.log(f"🏁 Worker {worker_id} finished queue")
        return

    self.processing[worker_id] = True

    number = queue.popleft()

    self.current_number[worker_id] = number

    self.attempts_per_process.setdefault(number, 0)

    self.log_new(f"🚀 Worker {worker_id} started process {number}")

    if not hasattr(self, "_workers"):
        self._workers = {}

    worker = SeleniumWorker(self, worker_id)

    worker.worker_finished.connect(self._finish_current_process)

    worker.error.connect(self._worker_error)

    self._workers[worker_id] = worker

    self.log_new(f"🧵 Worker thread START {worker_id}")

    worker.start()


def _worker_error(self, worker_id, message):
    self.processing[worker_id] = False

    _retire_worker(self, worker_id)

    QTimer.singleShot(
        ms(DELAY_BETWEEN_PROCESSES), lambda: self._process_next(worker_id)
    )


def _finish_current_process(self, worker_id):
    self.log_new(f"✅ FINISHING worker {worker_id}")
    self.log_new(
        f"📌 Current process before clearing: " f"{self.current_number.get(worker_id)}"
    )

    number = self.current_number.get(worker_id)

    self.processing[worker_id] = False
    self.current_number[worker_id] = None

    _retire_worker(self, worker_id)

    if number and number in self.completed_processes:
        self.extracted_processes += 1
        self._update_ui_counter()

    self.log_new(f"🔄 Scheduling next process for worker {worker_id}")

    delay = getattr(self, "_next_delay_ms", {}).pop(worker_id, None)
    if delay is None:
        delay = ms(DELAY_BETWEEN_PROCESSES)

    QTimer.singleShot(delay, lambda: self._process_next(worker_id))
