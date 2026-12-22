"""A small local desktop interface for EchoBard."""
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from help_window import show_help

ROOT = Path(__file__).resolve().parent


class EchoBard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("EchoBard")
        self.geometry("720x450")
        self.minsize(620, 420)
        self.events = queue.Queue()
        self.running = False
        self.last_output = None
        self.guide = tk.StringVar()
        self.reference = tk.StringVar()
        self.output = tk.StringVar(value=str(ROOT / "outputs" / "converted.wav"))
        self.steps = tk.IntVar(value=30)
        self.pitch = tk.IntVar(value=0)
        self.status = tk.StringVar(value="Choose a guide vocal and a voice reference.")
        self.protocol("WM_DELETE_WINDOW", self.close_window)
        panel = ttk.Frame(self, padding=18)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(1, weight=1)
        ttk.Label(panel, text="EchoBard", font=("Segoe UI", 18, "bold")).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(panel, text="Convert a short isolated vocal to a reference voice.").grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 14))
        self.file_row(panel, 2, "Guide vocal", self.guide, False)
        self.file_row(panel, 3, "Your voice", self.reference, False)
        self.file_row(panel, 4, "Output WAV", self.output, True)
        settings = ttk.Frame(panel)
        settings.grid(row=5, column=0, columnspan=3, sticky="w", pady=12)
        ttk.Label(settings, text="Pitch shift (semitones)").pack(side="left")
        ttk.Spinbox(settings, from_=-12, to=12, textvariable=self.pitch, width=5).pack(side="left", padx=(8, 24))
        ttk.Label(settings, text="Quality steps").pack(side="left")
        ttk.Spinbox(settings, from_=4, to=100, textvariable=self.steps, width=5).pack(side="left", padx=8)
        buttons = ttk.Frame(panel)
        buttons.grid(row=6, column=0, columnspan=3, sticky="w")
        self.convert_button = ttk.Button(buttons, text="Convert", command=self.start_conversion)
        self.convert_button.pack(side="left")
        self.play_button = ttk.Button(buttons, text="Open output", command=self.open_output, state="disabled")
        self.play_button.pack(side="left", padx=8)
        ttk.Button(buttons, text="MIDI + lyrics…", command=self.open_midi).pack(side="left", padx=8)
        ttk.Button(buttons, text="Help", command=lambda: show_help(self)).pack(side="left", padx=8)
        ttk.Label(panel, textvariable=self.status, wraplength=660).grid(row=7, column=0, columnspan=3, sticky="w", pady=(14, 8))
        self.log = tk.Text(panel, height=8, wrap="word", state="disabled")
        self.log.grid(row=8, column=0, columnspan=3, sticky="nsew")
        panel.rowconfigure(8, weight=1)
        self.bind("<F1>", lambda event: show_help(self))
        self.after(100, self.poll_events)

    def file_row(self, parent, row, label, variable, save):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=5, padx=(0, 10))
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=5)
        def browse():
            if save:
                path = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV audio", "*.wav")])
            else:
                path = filedialog.askopenfilename(filetypes=[("Audio files", "*.wav *.flac *.mp3 *.m4a *.ogg"), ("All files", "*.*")])
            if path:
                variable.set(path)
        ttk.Button(parent, text="Browse…", command=browse).grid(row=row, column=2, padx=(8, 0))

    def append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def start_conversion(self):
        if self.running:
            return
        try:
            guide, reference = Path(self.guide.get()).expanduser(), Path(self.reference.get()).expanduser()
            output_text = self.output.get().strip()
            if not self.guide.get().strip() or not guide.is_file():
                raise ValueError("Choose an existing guide vocal file.")
            if not self.reference.get().strip() or not reference.is_file():
                raise ValueError("Choose an existing voice reference file.")
            if not output_text or Path(output_text).suffix.lower() != ".wav":
                raise ValueError("Choose an output path ending in .wav.")
            output = Path(output_text).expanduser().resolve()
            if output.exists():
                raise ValueError("That output already exists. Choose a new filename.")
            steps, pitch = self.steps.get(), self.pitch.get()
            if not 4 <= steps <= 100 or not -12 <= pitch <= 12:
                raise ValueError("Use 4–100 steps and a pitch shift from -12 to 12.")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Check your settings", str(exc), parent=self)
            return
        cmd = [sys.executable, str(ROOT / "convert.py"), "--guide", str(guide.resolve()),
               "--reference", str(reference.resolve()), "--output", str(output),
               "--steps", str(steps), "--semitones", str(pitch)]
        checkpoint, config = ROOT / "models/manual/singing.pth", ROOT / "models/manual/singing.yml"
        if checkpoint.is_file() and config.is_file():
            cmd += ["--checkpoint", str(checkpoint), "--config", str(config)]
        self.running = True
        self.last_output = None
        self.play_button.configure(state="disabled")
        self.convert_button.configure(state="disabled")
        self.status.set("Converting… the first run may download models.")
        self.append_log("\nStarting conversion…\n")
        def worker():
            try:
                env = os.environ.copy()
                env["PYTHONUNBUFFERED"] = "1"
                process = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                           stderr=subprocess.STDOUT, text=True, errors="replace",
                                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for line in process.stdout:
                    self.events.put(("log", line))
                code = process.wait()
                self.events.put(("done", (code, output)))
            except Exception as exc:
                self.events.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def poll_events(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "log":
                    self.append_log(value)
                else:
                    self.running = False
                    self.convert_button.configure(state="normal")
                    if kind == "done" and value[0] == 0 and value[1].is_file():
                        self.last_output = value[1]
                        self.play_button.configure(state="normal")
                        self.status.set(f"Saved: {value[1]}")
                    else:
                        self.status.set("Conversion failed. See the details below.")
                        if kind == "error":
                            self.append_log(value + "\n")
        except queue.Empty:
            pass
        self.after(100, self.poll_events)

    def open_output(self):
        if self.last_output and self.last_output.is_file():
            os.startfile(self.last_output)

    def open_midi(self):
        try:
            from midi_window import MidiWindow
            MidiWindow(self)
        except ImportError as exc:
            messagebox.showerror("MIDI dependencies missing", f"Install mido in this environment.\n{exc}", parent=self)

    def close_window(self):
        if self.running:
            messagebox.showinfo("Conversion in progress", "Please wait for conversion to finish before closing EchoBard.", parent=self)
            return
        from midi_window import MidiWindow
        for child in self.winfo_children():
            if isinstance(child, MidiWindow) and not child.confirm_unsaved():
                return
        self.destroy()


if __name__ == "__main__":
    EchoBard().mainloop()
