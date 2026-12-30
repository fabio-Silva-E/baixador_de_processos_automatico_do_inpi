import os
import sys
from pathlib import Path


def app_folder():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent.parent


BASE_DIR = app_folder()

for folder_name in (
    "arquivos_de_prorrogacao",
    "arquivos_de_oposicao",
    "arquivos_semanais",
):
    (BASE_DIR / folder_name).mkdir(parents=True, exist_ok=True)


def resource_path(relative):
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative)
    return os.path.join(os.path.abspath("."), relative)


FIREFOX_PROFILE_PATH = BASE_DIR / "ui" / "firefox_profile"
FIREFOX_PROFILE_PATH.mkdir(parents=True, exist_ok=True)

FIREFOX_BIN_PATHS = [
    r"C:\Program Files\Mozilla Firefox\firefox.exe",
    r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
]

PROFILE_PATH = BASE_DIR / "ui" / "chrome_profile"
PROFILE_PATH.mkdir(parents=True, exist_ok=True)

ASSETS_DIR = BASE_DIR / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

path = ASSETS_DIR / "solver_button.png"

DOWNLOAD_DIR = BASE_DIR / "pdfs"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
chrome_path = BASE_DIR / "chrome" / "chrome.exe"
driver_path = BASE_DIR / "chromedriver" / "chromedriver.exe"
