"""A note-by-note lyric editor for a selected MIDI passage."""
import tkinter as tk
from tkinter import messagebox, ttk


PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


class LyricAlignmentDialog(tk.Toplevel):
    def __init__(self, parent, notes, ticks_per_beat, bpm, start_note, current_tokens):
        super().__init__(parent)
        self.parent = parent
        self.notes = notes
        self.start_note = start_note
        self.tokens = []
        self.title("Align lyrics to MIDI notes")
        self.geometry("570x610")
        self.minsize(470, 360)
        self.transient(parent)

        panel = ttk.Frame(self, padding=12)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Enter one syllable per note; use + to continue it. Check existing words if you changed the passage.",
                  wraplength=530).pack(anchor="w", pady=(0, 8))
        headings = ttk.Frame(panel)
        headings.pack(fill="x")
        for column, title, width in ((0, "Note #", 8), (1, "Pitch", 9), (2, "At (s)", 9),
                                     (3, "Length (s)", 11), (4, "Lyric / +", 20)):
            ttk.Label(headings, text=title, width=width).grid(row=0, column=column, sticky="w", padx=3)

        body = ttk.Frame(panel)
        body.pack(fill="both", expand=True)
        canvas = tk.Canvas(body, highlightthickness=0)
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        rows = ttk.Frame(canvas)
        window = canvas.create_window((0, 0), window=rows, anchor="nw")
        rows.columnconfigure(4, weight=1)
        rows.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))

        seconds_per_tick = 60 / bpm / ticks_per_beat
        for index, note in enumerate(notes):
            pitch = f"{PITCH_NAMES[note.pitch % 12]}{note.pitch // 12 - 1}"
            values = (str(start_note + index), pitch, f"{note.start * seconds_per_tick:.2f}",
                      f"{(note.end - note.start) * seconds_per_tick:.2f}")
            for column, value in enumerate(values):
                ttk.Label(rows, text=value).grid(row=index, column=column, sticky="w", padx=3, pady=2)
            entry = ttk.Entry(rows, width=22)
            entry.grid(row=index, column=4, sticky="ew", padx=3, pady=2)
            if index < len(current_tokens):
                entry.insert(0, current_tokens[index])
            self.tokens.append(entry)

        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", pady=(10, 0))
        ttk.Button(buttons, text="Apply lyrics", command=self.apply).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left", padx=8)
        self.tokens[0].focus_set()
        self.grab_set()

    def apply(self):
        tokens = [entry.get().strip() for entry in self.tokens]
        for index, token in enumerate(tokens):
            if len(token.split()) != 1:
                messagebox.showerror("Check lyrics", f"MIDI note {self.start_note + index} needs one syllable or +.",
                                     parent=self)
                self.tokens[index].focus_set()
                return
        if tokens[0] == "+":
            messagebox.showerror("Check lyrics", "The first note cannot continue a previous syllable.", parent=self)
            self.tokens[0].focus_set()
            return
        self.parent.lyrics.delete("1.0", "end")
        self.parent.lyrics.insert("1.0", " ".join(tokens))
        self.parent.status.set(f"Aligned {len(tokens)} notes. Listen to the guide and adjust any unclear words.")
        self.destroy()
