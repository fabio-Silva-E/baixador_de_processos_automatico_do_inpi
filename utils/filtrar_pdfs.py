
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Iterable

try:
    from openpyxl import Workbook, load_workbook
except ImportError as exc:
    raise SystemExit("Install openpyxl: python -m pip install openpyxl") from exc


HEADER = "Numero_Processo"


def process_name(path: Path, is_pdf: bool) -> str:
    return path.stem if is_pdf else path.name


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Create or update process list")
        self.geometry("760x540")
        self.minsize(620, 420)
        self.items: list[tuple[Path, bool]] = []
        self._build()

    def _build(self) -> None:
        frame = ttk.Frame(self, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)

        ttk.Label(
            frame,
            text=("Choose a folder to read the names of its subfolders and PDFs located "
                  "directly inside it. You can also select PDFs directly."),
            wraplength=710,
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        list_frame = ttk.Frame(frame)
        list_frame.grid(row=1, column=0, sticky="nsew")
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        self.item_list = tk.Listbox(list_frame, selectmode="extended")
        self.item_list.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.item_list.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.item_list.configure(yscrollcommand=scroll.set)

        buttons = ttk.Frame(frame)
        buttons.grid(row=2, column=0, sticky="w", pady=8)
        ttk.Button(buttons, text="Read folder contents…", command=self.add_folders).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Add PDFs…", command=self.add_pdfs).pack(side="left", padx=6)
        ttk.Button(buttons, text="Remove selected", command=self.remove).pack(side="left", padx=6)
        ttk.Button(buttons, text="Clear list", command=self.clear).pack(side="left", padx=6)

        ttk.Label(
            frame,
            text="Optional: choose an existing XLSX to add processes. "
                 "If none is selected, a new file will be created with the Numero_Processo header.",
            wraplength=710,
        ).grid(row=3, column=0, sticky="w", pady=(6, 4))
        excel_frame = ttk.Frame(frame)
        excel_frame.grid(row=4, column=0, sticky="ew")
        excel_frame.columnconfigure(0, weight=1)
        self.xlsx_var = tk.StringVar()
        ttk.Entry(excel_frame, textvariable=self.xlsx_var).grid(row=0, column=0, sticky="ew")
        ttk.Button(excel_frame, text="Select existing XLSX…", command=self.choose_xlsx).grid(row=0, column=1, padx=(8, 0))
        ttk.Button(excel_frame, text="Remove XLSX", command=lambda: self.xlsx_var.set("")).grid(row=0, column=2, padx=(6, 0))

        self.status = tk.StringVar(value="No items added.")
        ttk.Label(frame, textvariable=self.status).grid(row=5, column=0, sticky="w", pady=8)
        ttk.Button(frame, text="Create / update XLSX…", command=self.generate).grid(row=6, column=0, sticky="e")

    def add_folders(self) -> None:
        while True:
            selected_path = filedialog.askdirectory(title="Select the folder containing subfolders and/or PDFs", parent=self)
            if not selected_path:
                break
            path = Path(selected_path)
            found_items = sorted(
                (p for p in path.iterdir()
                 if not p.is_symlink() and (p.is_dir() or (p.is_file() and p.suffix.casefold() == ".pdf"))),
                key=lambda p: p.name.casefold(),
            )
            for item in found_items:
                self._add(item, item.is_file())
            if not found_items:
                messagebox.showinfo("Empty folder", f"No subfolders or PDFs were found directly inside:\n{path}", parent=self)
            if not messagebox.askyesno("Read another folder?", "Do you want to select another folder?", parent=self):
                break

    def add_pdfs(self) -> None:
        selected_paths = filedialog.askopenfilenames(
            title="Select one or more PDF files",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
            parent=self,
        )
        self._add_many((Path(p) for p in selected_paths), True)

    def _add(self, path: Path, is_pdf: bool) -> None:
        if any(p == path for p, _ in self.items):
            return
        self.items.append((path, is_pdf))
        label = f"PDF: {path}" if is_pdf else f"Subfolder: {path}"
        self.item_list.insert("end", label)
        self.status.set(f"{len(self.items)} item(s) selected.")

    def _add_many(self, paths: Iterable[Path], is_pdf: bool) -> None:
        for path in paths:
            self._add(path, is_pdf)

    def remove(self) -> None:
        for idx in reversed(self.item_list.curselection()):
            self.item_list.delete(idx)
            del self.items[idx]
        self.status.set(f"{len(self.items)} item(s) selected.")

    def clear(self) -> None:
        self.items.clear()
        self.item_list.delete(0, "end")
        self.status.set("No items added.")

    def choose_xlsx(self) -> None:
        path = filedialog.askopenfilename(
            title="Select the existing spreadsheet",
            filetypes=[("Excel spreadsheets", "*.xlsx"), ("All files", "*.*")],
            parent=self,
        )
        if path:
            self.xlsx_var.set(path)

    def _read_existing(self, path: Path):
        wb = load_workbook(path)
        ws = wb[wb.sheetnames[0]]
        columns = [i + 1 for i, cell in enumerate(ws[1])
                   if str(cell.value or "").strip().casefold() == HEADER.casefold()]
        if len(columns) != 1:
            wb.close()
            raise ValueError(f"The first sheet must have exactly one header '{HEADER}' in the first row.")
        column = columns[0]
        existing = {
            str(ws.cell(row, column).value).strip().casefold()
            for row in range(2, ws.max_row + 1)
            if ws.cell(row, column).value is not None
        }
        return wb, ws, column, existing

    def generate(self) -> None:
        if not self.items:
            messagebox.showwarning("Empty list", "Add at least one folder or PDF.", parent=self)
            return

        destination_text = self.xlsx_var.get().strip()
        if not destination_text:
            destination_text = filedialog.asksaveasfilename(
                title="Save new process list",
                defaultextension=".xlsx",
                initialfile="processos.xlsx",
                filetypes=[("Excel spreadsheet", "*.xlsx")],
                parent=self,
            )
        if not destination_text:
            return
        destination = Path(destination_text)
        if destination.suffix.casefold() != ".xlsx":
            messagebox.showerror("Invalid format", "The destination file must have an .xlsx extension.", parent=self)
            return

        names = list(dict.fromkeys(process_name(p, is_pdf).strip() for p, is_pdf in self.items if process_name(p, is_pdf).strip()))
        if not names:
            messagebox.showwarning("No names", "Could not obtain names of the selected items.", parent=self)
            return

        wb = None
        try:
            if destination.exists():
                wb, ws, column, existing = self._read_existing(destination)
            else:
                wb = Workbook()
                ws = wb.active
                ws.cell(1, 1, HEADER)
                column = 1
                existing = set()

            new_values = [name for name in names if name.casefold() not in existing]
            row = ws.max_row + 1
            for index, name in enumerate(new_values):
                ws.cell(row + index, column, name)
            wb.save(destination)
            wb.close()
            messagebox.showinfo(
                "Completed",
                f"File saved: {destination}\nNames read: {len(names)}\nNew names added: {len(new_values)}\nDuplicates ignored: {len(names) - len(new_values)}",
                parent=self,
            )
        except Exception as error:
            if wb is not None:
                wb.close()
            messagebox.showerror("Error creating/updating XLSX", str(error), parent=self)


if __name__ == "__main__":
    App().mainloop()
