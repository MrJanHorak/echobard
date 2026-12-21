"""Review converted MIDI sections before exporting a longer vocal."""
import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk


class SectionWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("Converted sections")
        self.geometry("760x390")
        self.minsize(600, 300)
        self.transient(parent)
        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Sections are placed at their original MIDI times when you export.",
                  wraplength=700).pack(anchor="w", pady=(0, 8))
        columns = ("start", "notes", "time", "file", "state")
        self.table = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        for column, label, width in (("start", "Start note", 85), ("notes", "Notes", 65),
                                     ("time", "At (s)", 70), ("file", "Converted WAV", 390),
                                     ("state", "File", 65)):
            self.table.heading(column, text=label)
            self.table.column(column, width=width, minwidth=50)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        buttons = ttk.Frame(self)
        buttons.pack(fill="x", padx=12, pady=(0, 12))
        ttk.Button(buttons, text="Open selected WAV", command=self.open_selected).pack(side="left")
        ttk.Button(buttons, text="Remove selected", command=self.remove_selected).pack(side="left", padx=8)
        ttk.Button(buttons, text="Close", command=self.destroy).pack(side="right")
        self.refresh()

    def refresh(self):
        for item in self.table.get_children():
            self.table.delete(item)
        for index, section in enumerate(self.parent.sections):
            path = Path(section["voice_wav"])
            self.table.insert("", "end", iid=str(index), values=(section.get("start_note", "?"),
                              section.get("note_count", "?"), f"{float(section['start_seconds']):.2f}", path.name,
                              "Found" if path.is_file() else "Missing"))

    def selected_index(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showinfo("Choose a section", "Select a row first.", parent=self)
            return None
        return int(selected[0])

    def open_selected(self):
        index = self.selected_index()
        if index is not None:
            path = Path(self.parent.sections[index]["voice_wav"])
            if path.is_file():
                os.startfile(path)
            else:
                messagebox.showerror("Missing WAV", f"File not found: {path}", parent=self)

    def remove_selected(self):
        if self.parent.running:
            messagebox.showinfo("Busy", "Wait for the current job to finish.", parent=self)
            return
        index = self.selected_index()
        if index is not None:
            self.parent.sections.pop(index)
            self.parent.update_section_status()
            self.parent.status.set("Section removed. Save the project to keep this change.")
            self.refresh()
