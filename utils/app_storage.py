"""Locations for application settings and diagnostic logs."""

import shutil
import sys
from pathlib import Path


APP_DIR = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
           else Path(__file__).resolve().parent.parent)
CONFIG_LOG_DIR = APP_DIR / "config_logs"
CONFIG_LOG_DIR.mkdir(parents=True, exist_ok=True)
CREDENTIALS_DIR = APP_DIR / "credenciais"
SETTINGS_DIR = APP_DIR / "configuracoes"
CREDENTIALS_DIR.mkdir(parents=True, exist_ok=True)
SETTINGS_DIR.mkdir(parents=True, exist_ok=True)


def migrate_legacy_files() -> None:
    for name, folder in (
        ("credenciais.xlsx", CREDENTIALS_DIR),
        ("config_ui.txt", SETTINGS_DIR),
        ("window_pos.txt", SETTINGS_DIR),
        ("lista_processos_selecionada.txt", SETTINGS_DIR),
    ):
        destination = folder / name
        for source in (APP_DIR / name, CONFIG_LOG_DIR / name):
            if source.is_file() and not destination.exists():
                try:
                    shutil.move(str(source), str(destination))
                except OSError:
                    pass
    sources = [
        *(APP_DIR / name for name in (
            "crash.log", "faulthandler.log", "fatal_dump.log",
        )),
        APP_DIR / "data" / "intervalo_dias.txt",
        APP_DIR / "data" / "monitorar_datas.log",
        *(APP_DIR / "logs").glob("*.log*"),
        *APP_DIR.glob("crash.log.*"),
    ]
    for source in sources:
        destination = CONFIG_LOG_DIR / source.name
        if source.is_file() and not destination.exists():
            try:
                shutil.move(str(source), str(destination))
            except OSError:
                pass


migrate_legacy_files()
