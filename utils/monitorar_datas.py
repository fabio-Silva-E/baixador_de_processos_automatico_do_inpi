"""Independent Windows reminder process for research dates in data/data.txt."""

import ctypes
import json
import sys
import time
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils.app_storage import CONFIG_LOG_DIR


CHECK_EVERY_SECONDS = 60
DEFAULT_INTERVAL_DAYS = 30
_INSTANCE_MUTEX = None


def get_app_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def read_interval(data_directory: Path) -> tuple[int, str]:
    try:
        saved = (CONFIG_LOG_DIR / "intervalo_dias.txt").read_text(encoding="utf-8").strip()
        parts = saved.replace("\t", " ").split()
        value = max(1, int(parts[0]))
        unit = parts[1].casefold() if len(parts) > 1 else "dias"
        return value, unit if unit in {"dias", "minutos"} else "dias"
    except (OSError, ValueError):
        return DEFAULT_INTERVAL_DAYS, "dias"


def read_research_dates(date_file: Path) -> list[tuple[str, datetime]]:
    if not date_file.exists():
        return []

    entries = []
    for line in date_file.read_text(encoding="utf-8").splitlines():
        if "\t" not in line:
            continue
        folder_name, date_text = line.split("\t", 1)
        try:
            registered = datetime.fromisoformat(date_text.strip())
            if registered.tzinfo is None:
                registered = registered.astimezone()
            entries.append((folder_name.strip(), registered))
        except ValueError:
            continue
    return entries


def show_windows_alert(message: str) -> None:
    ctypes.windll.user32.MessageBoxW(
        None,
        message,
        "Nova pesquisa de processos necessária",
        0x00000040 | 0x00040000,
    )


def ensure_single_instance() -> bool:
    global _INSTANCE_MUTEX
    _INSTANCE_MUTEX = ctypes.windll.kernel32.CreateMutexW(
        None, False, "INPI_ProcessDateMonitor_Mutex"
    )
    return ctypes.windll.kernel32.GetLastError() != 183


def check_due_folders(data_directory: Path, sent_file: Path) -> None:
    interval_value, interval_unit = read_interval(data_directory)
    interval_seconds = interval_value * (60 if interval_unit == "minutos" else 86400)
    now = datetime.now().astimezone()
    try:
        sent = json.loads(sent_file.read_text(encoding="utf-8"))
        if not isinstance(sent, dict):
            sent = {}
    except (OSError, ValueError):
        sent = {}

    due = []
    for folder_name, registered in read_research_dates(data_directory / "data.txt"):
        elapsed_seconds = (now - registered).total_seconds()
        if elapsed_seconds < interval_seconds:
            sent.pop(folder_name, None)
            continue
        registered_key = (
            f"{registered.isoformat(timespec='seconds')}|"
            f"{interval_value}:{interval_unit}"
        )
        if sent.get(folder_name) != registered_key:
            elapsed = int(
                elapsed_seconds // (86400 if interval_unit == "dias" else 60)
            )
            due.append((folder_name, elapsed))
            sent[folder_name] = registered_key

    sent_file.parent.mkdir(parents=True, exist_ok=True)
    sent_file.write_text(
        json.dumps(sent, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if due:
        lines = "\n".join(
            f"• {name}: pesquisada há {elapsed} {interval_unit}"
            for name, elapsed in due
        )
        show_windows_alert(
            f"O intervalo de {interval_value} {interval_unit} venceu. "
            f"Pesquise novamente:\n\n{lines}"
        )


def main() -> None:
    if not ensure_single_instance():
        return
    data_directory = get_app_directory() / "data"
    sent_file = data_directory / "alertas_enviados.json"
    while True:
        try:
            check_due_folders(data_directory, sent_file)
        except Exception as error:
            error_file = CONFIG_LOG_DIR / "monitorar_datas.log"
            data_directory.mkdir(parents=True, exist_ok=True)
            with error_file.open("a", encoding="utf-8") as log_file:
                log_file.write(f"{datetime.now().isoformat(timespec='seconds')} {error}\n")
        time.sleep(CHECK_EVERY_SECONDS)


if __name__ == "__main__":
    main()
