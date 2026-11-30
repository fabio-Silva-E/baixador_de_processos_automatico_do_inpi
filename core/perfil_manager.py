import json
import shutil
from pathlib import Path

from config.paths import PROFILE_PATH


ITEMS_TO_PRESERVE = {
    "Preferences",
    "Secure Preferences",
    "Extensions",
}

ROOT_ITEMS_TO_PRESERVE = {
    "Default",
    "Local State",
}


def _fix_exit_type(preferences_path: Path):

    if not preferences_path.exists():
        return

    try:
        with open(preferences_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        profile = data.get("profile")

        if isinstance(profile, dict):
            profile["exit_type"] = "Normal"
            profile["exited_cleanly"] = True

        with open(preferences_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    except Exception as e:
        print(f"⚠️ Could not fix exit_type in Preferences: {e}")


def _clean_profile_root(profile_folder: Path) -> int:

    if not profile_folder.exists():
        return 0

    deleted_count = 0

    for item in profile_folder.iterdir():

        if item.name in ROOT_ITEMS_TO_PRESERVE:
            continue

        try:
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
            deleted_count += 1
        except Exception as e:
            print(f"⚠️ Could not delete {item.name}: {e}")

    return deleted_count


def reset_worker_profile(worker_id: int, browser: str) -> bool:

    profile_folder = Path(PROFILE_PATH) / browser / f"profile_{worker_id}"
    default_folder = profile_folder / "Default"

    if not default_folder.exists():
        return False

    deleted_count = 0

    for item in default_folder.iterdir():

        if item.name in ITEMS_TO_PRESERVE:
            continue

        try:
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
            deleted_count += 1
        except Exception as e:
            print(f"⚠️ Could not delete {item.name}: {e}")

    deleted_count += _clean_profile_root(profile_folder)

    _fix_exit_type(default_folder / "Preferences")

    print(
        f"🧹 Profile '{browser}/profile_{worker_id}' cleaned ({deleted_count} item(s) deleted)."
    )

    return True


def reset_all_profiles(browser: str) -> list:

    browser_folder = Path(PROFILE_PATH) / browser

    if not browser_folder.exists():
        return []

    profile_folders = sorted(
        p.name
        for p in browser_folder.iterdir()
        if p.is_dir() and p.name.startswith("profile_")
    )

    reset_profiles = []

    for name in profile_folders:
        worker_id_str = name.replace("profile_", "")

        try:
            worker_id = int(worker_id_str)
        except ValueError:
            continue

        if reset_worker_profile(worker_id, browser):
            reset_profiles.append(name)

    return reset_profiles
