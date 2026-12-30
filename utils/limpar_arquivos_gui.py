
from __future__ import annotations

import math
import shutil
import unicodedata
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

try:
    from openpyxl import load_workbook
except ImportError as exc:
    raise SystemExit("Install openpyxl: python -m pip install openpyxl") from exc

PROCESS_HEADER = "numero_processo"


def normalize(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        text = str(int(value))
    else:
        text = str(value)
    text = unicodedata.normalize("NFKC", text)
    return " ".join(text.split()).casefold()


def load_processes(file: Path) -> set[str]:
    wb = load_workbook(file, read_only=True, data_only=True)
    try:
        ws = wb[wb.sheetnames[0]]
        headers = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
        indices = [i for i, value in enumerate(headers)
                   if normalize(value) == PROCESS_HEADER]
        if len(indices) != 1:
            raise ValueError(
                "Could not find exactly one 'Numero_Processo' header "
                "in the first row of the first XLSX sheet."
            )
        index = indices[0]
        processes = set()
        for row in ws.iter_rows(min_row=2, values_only=True):
            if index < len(row):
                key = normalize(row[index])
                if key:
                    processes.add(key)
        return processes
    finally:
        wb.close()


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Limpar pastas e PDFs")
        self.mode_var = tk.StringVar(value="Pastas")
        self.geometry("760x560")
        self.minsize(620, 420)

        self.folder_var = tk.StringVar(value=str(Path.cwd() / "pdfs"))
        self.xlsx_var = tk.StringVar(value=str(Path.cwd() / "processos.xlsx"))
        self.status_var = tk.StringVar(value="Choose the paths and click 'Compare'.")
        self.unmatched_items: list[Path] = []
        self.analyzed_folder: Path | None = None
        self._build_interface()

    def _build_interface(self) -> None:
        root = ttk.Frame(self, padding=14)
        root.pack(fill="both", expand=True)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(3, weight=1)

        ttk.Label(root, text="Folder containing folders or PDFs:").grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=5
        )
        ttk.Entry(root, textvariable=self.folder_var).grid(row=0, column=1, sticky="ew", pady=5)
        ttk.Button(root, text="Browse…", command=self.choose_folder).grid(
            row=0, column=2, padx=(8, 0), pady=5
        )

        ttk.Label(root, text="XLSX spreadsheet:").grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=5
        )
        ttk.Entry(root, textvariable=self.xlsx_var).grid(row=1, column=1, sticky="ew", pady=5)
        ttk.Button(root, text="Browse…", command=self.choose_xlsx).grid(
            row=1, column=2, padx=(8, 0), pady=5
        )

        ttk.Label(
            root,
            text="Comparison uses the Numero_Processo column from the first XLSX sheet.",
        ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 5))

        list_frame = ttk.Frame(root)
        list_frame.grid(row=3, column=0, columnspan=3, sticky="nsew", pady=6)
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        self.item_list = ttk.Treeview(list_frame, columns=("name",), show="headings", selectmode="extended")
        self.item_list.heading("name", text="Items without matching Numero_Processo")
        self.item_list.column("name", anchor="w", width=650)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.item_list.yview)
        self.item_list.configure(yscrollcommand=scrollbar.set)
        self.item_list.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        ttk.Label(root, textvariable=self.status_var, wraplength=710).grid(
            row=4, column=0, columnspan=3, sticky="w", pady=(8, 4)
        )
        ttk.Label(root, text="Modo:").grid(row=6, column=0, sticky="w", pady=5)
        mode = ttk.Combobox(root, textvariable=self.mode_var, values=("Pastas", "PDFs"), state="readonly")
        mode.grid(row=6, column=1, sticky="ew", pady=5)
        mode.bind("<<ComboboxSelected>>", lambda event: self._invalidate_preview())
        buttons = ttk.Frame(root)
        buttons.grid(row=5, column=0, columnspan=3, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="Compare", command=self.compare).pack(side="left", padx=5)
        self.btn_delete = ttk.Button(
            buttons, text="Delete listed items…", command=self.delete, state="disabled"
        )
        self.btn_delete.pack(side="left", padx=5)

    def choose_folder(self) -> None:
        selected_path = filedialog.askdirectory(title="Select the folder containing folders or PDFs")
        if selected_path:
            self.folder_var.set(selected_path)
            self._invalidate_preview()

    def choose_xlsx(self) -> None:
        selected_path = filedialog.askopenfilename(
            title="Select the process spreadsheet",
            filetypes=[("Excel spreadsheets", "*.xlsx"), ("All files", "*.*")],
        )
        if selected_path:
            self.xlsx_var.set(selected_path)
            self._invalidate_preview()

    def _invalidate_preview(self) -> None:
        self.unmatched_items = []
        self.analyzed_folder = None
        self.btn_delete.configure(state="disabled")
        for item in self.item_list.get_children():
            self.item_list.delete(item)
        self.status_var.set("Paths changed. Click 'Compare' to generate a new preview.")

    def compare(self) -> None:
        folder = Path(self.folder_var.get()).expanduser().resolve()
        xlsx = Path(self.xlsx_var.get()).expanduser().resolve()
        if not folder.is_dir():
            messagebox.showerror("Invalid folder", f"The folder was not found:\n{folder}", parent=self)
            return
        if not xlsx.is_file() or xlsx.suffix.casefold() != ".xlsx":
            messagebox.showerror("Invalid file", "Select an existing .xlsx file.", parent=self)
            return
        try:
            processes = load_processes(xlsx)
        except Exception as error:
            messagebox.showerror("Error reading the spreadsheet", str(error), parent=self)
            return

        if self.mode_var.get() == "Pastas":
            candidates = sorted(
                (p for p in folder.iterdir() if p.is_dir() and not p.is_symlink()),
                key=lambda p: p.name.casefold(),
            )
            unmatched_paths = [p for p in candidates if normalize(p.name) not in processes]
        else:
            candidates = sorted(
                (p for p in folder.iterdir()
                 if p.is_file() and p.suffix.casefold() == ".pdf" and not p.is_symlink()),
                key=lambda p: p.name.casefold(),
            )
            unmatched_paths = [p for p in candidates if normalize(p.stem) not in processes]
        self.unmatched_items = unmatched_paths
        self.analyzed_folder = folder
        for item in self.item_list.get_children():
            self.item_list.delete(item)
        for item_path in unmatched_paths:
            self.item_list.insert("", "end", values=(item_path.name,))

        self.status_var.set(
            f"Comparison completed: {len(candidates)} items checked, "
            f"{len(processes)} processes read and {len(unmatched_paths)} items without matches. "
            "Nothing was deleted."
        )
        self.btn_delete.configure(state="normal" if unmatched_paths else "disabled")

    def delete(self) -> None:
        if not self.analyzed_folder or not self.unmatched_items:
            return
        names = "\n".join(f"• {p.name}" for p in self.unmatched_items[:12])
        if len(self.unmatched_items) > 12:
            names += f"\n… and {len(self.unmatched_items) - 12} more item(s)"
        confirm = messagebox.askyesno(
            "Confirm permanent deletion",
            f"The following will be permanently deleted: {len(self.unmatched_items)} item(s):\n\n"
            f"{names}\n\nDo you want to continue?",
            icon="warning",
            parent=self,
        )
        if not confirm:
            return

        removed_count = 0
        try:
            for folder in self.unmatched_items:
                if folder.parent != self.analyzed_folder or folder.is_symlink():
                    raise RuntimeError(f"Unexpected target; deletion interrupted: {folder}")
                if folder.exists():
                    if folder.is_dir():
                        shutil.rmtree(folder)
                    else:
                        folder.unlink()
                    removed_count += 1
        except Exception as error:
            messagebox.showerror(
                "Error during deletion",
                f"Deleted {removed_count} item(s) before the error:\n{error}",
                parent=self,
            )
            self.compare()
            return

        messagebox.showinfo("Completed", f"Items deleted: {removed_count}.", parent=self)
        self.compare()


if __name__ == "__main__":
    App().mainloop()
