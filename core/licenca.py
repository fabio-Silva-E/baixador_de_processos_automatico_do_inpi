import uuid
import hashlib
import hmac
import os
from datetime import datetime
from pathlib import Path


APP_FOLDER = Path(os.getenv("LOCALAPPDATA")) / "InpiBusca"
APP_FOLDER.mkdir(parents=True, exist_ok=True)

LICENSE_FILE = APP_FOLDER / "sys.dat"
OPENINGS_FILE = APP_FOLDER / "aberturas.dat"
TRIAL_OPENINGS_LIMIT = 4

SECRET = "3f9a1b7e2c4d8f6a0e5b9c3d7f1a4e8b2c6f0d4a8e3b7c1f5a9d2e6b0c4f8a2"




def get_machine_id() -> str:
    mac = uuid.getnode()
    return hashlib.sha256(str(mac).encode()).hexdigest()




def validate_license(license_key: str) -> bool:
    try:
        parts = license_key.strip().split("|")
        if len(parts) != 3:
            return False

        license_machine_id, expiration_date, received_signature = parts

        if license_machine_id != get_machine_id():
            return False

        data = f"{license_machine_id}|{expiration_date}"
        expected_signature = hmac.new(
            SECRET.encode(), data.encode(), hashlib.sha256
        ).hexdigest()

        if received_signature != expected_signature:
            return False

        valid_until = datetime.strptime(expiration_date, "%Y-%m-%d")
        if datetime.now() > valid_until:
            return False

        return True

    except Exception:
        return False




def generate_license(machine_id: str, expiration_date: str) -> str:

    data = f"{machine_id}|{expiration_date}"
    signature = hmac.new(SECRET.encode(), data.encode(), hashlib.sha256).hexdigest()
    return f"{machine_id}|{expiration_date}|{signature}"




def save_license(license_key: str):
    with open(LICENSE_FILE, "w") as f:
        f.write(license_key.strip())


def load_license():
    if LICENSE_FILE.exists():
        with open(LICENSE_FILE, "r") as f:
            return f.read().strip()
    return None




def is_license_valid() -> bool:
    license_key = load_license()
    return bool(license_key and validate_license(license_key))


def load_openings() -> int:
    try:
        return max(0, int(OPENINGS_FILE.read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        return 0


def register_opening() -> int:
    openings = load_openings() + 1
    OPENINGS_FILE.write_text(str(openings), encoding="utf-8")
    return openings


def days_remaining():
    license_key = load_license()
    if not license_key:
        return None
    try:
        _, expiration_date, _ = license_key.split("|")
        valid_until = datetime.strptime(expiration_date, "%Y-%m-%d")
        delta = valid_until - datetime.now()
        return max(0, delta.days)
    except Exception:
        return None
