
from datetime import datetime
from pathlib import Path


def update_folder_date(workspace: str | Path, data_directory: str | Path) -> Path:
    """Update the date associated with a workspace in data/data.txt."""
    workspace = Path(workspace)
    data_folder = Path(data_directory)
    data_folder.mkdir(parents=True, exist_ok=True)
    created_at = datetime.now().astimezone()
    destination = data_folder / "data.txt"

    entries = {}
    if destination.exists():
        for line in destination.read_text(encoding="utf-8").splitlines():
            if "\t" in line:
                folder_name, date_value = line.split("\t", 1)
                if folder_name.strip():
                    entries[folder_name.strip()] = date_value.strip()

    entries[workspace.name] = created_at.isoformat(timespec="seconds")
    with destination.open("w", encoding="utf-8", newline="") as date_file:
        for folder_name, date_value in entries.items():
            date_file.write(f"{folder_name}\t{date_value}\n")
    return destination
