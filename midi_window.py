"""MIDI and lyrics experiment for the EchoBard desktop application."""
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import mido
from lyric_alignment import LyricAlignmentDialog
from midi_score import load_score
from prepare_lyrics import draft_words

ROOT = Path(__file__).resolve().parent
PHONEMIZER = "OpenUtau.Core.DiffSinger.DiffSingerEnglishPhonemizer"


class MidiWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("EchoBard — MIDI experiment")
        self.geometry("800x690")
        self.minsize(700, 600)
        self.protocol("WM_DELETE_WINDOW", self.close_window)
        self.events = queue.Queue()
        self.running = False
        self.last_output = None
        self.midi, self.reference = tk.StringVar(), tk.StringVar(value=parent.reference.get())
        self.output = tk.StringVar(value=str(ROOT / "outputs" / "midi-vocal.wav"))
        self.track, self.start_note, self.notes = tk.IntVar(value=0), tk.IntVar(value=0), tk.IntVar(value=8)
        self.steps, self.cfg = tk.IntVar(value=30), tk.DoubleVar(value=0.7)
        self.pitch = tk.IntVar(value=0)
        self.save_guide = tk.BooleanVar(value=True)
        self.device = tk.StringVar(value="Choose a guide renderer")
        self.status = tk.StringVar(value="Choose a MIDI, a voice reference, and a guide renderer.")
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text="MIDI + lyrics", font=("Segoe UI", 17, "bold")).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(frame, text="Start with a short vocal melody. One lyric token is needed for each note.").grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 10))
        self.file_row(frame, 2, "MIDI file", self.midi, [("MIDI", "*.mid *.midi")])
        self.file_row(frame, 3, "Your voice", self.reference, [("Audio", "*.wav *.flac *.mp3 *.m4a")])
        self.file_row(frame, 4, "Output WAV", self.output, [("WAV", "*.wav")], save=True)
        options = ttk.Frame(frame)
        options.grid(row=5, column=0, columnspan=3, sticky="w", pady=8)
        ttk.Label(options, text="Track (zero-based)").pack(side="left")
        ttk.Spinbox(options, from_=0, to=255, textvariable=self.track, width=5).pack(side="left", padx=6)
        ttk.Button(options, text="Inspect tracks", command=self.inspect_tracks).pack(side="left", padx=(0, 18))
        ttk.Label(options, text="Start note").pack(side="left")
        ttk.Spinbox(options, from_=0, to=10000, textvariable=self.start_note, width=5).pack(side="left", padx=6)
        ttk.Label(options, text="Notes").pack(side="left")
        ttk.Spinbox(options, from_=1, to=100, textvariable=self.notes, width=5).pack(side="left", padx=6)
        ttk.Button(options, text="Preview length", command=self.preview_selection).pack(side="left", padx=6)
        ttk.Label(frame, text="Lyrics: edit the draft to match notes; use + to extend a syllable.").grid(row=6, column=0, columnspan=3, sticky="w")
        self.lyrics = tk.Text(frame, height=4, wrap="word")
        self.lyrics.grid(row=7, column=0, columnspan=3, sticky="ew", pady=5)
        lyric_buttons = ttk.Frame(frame)
        lyric_buttons.grid(row=8, column=0, columnspan=3, sticky="w")
        ttk.Button(lyric_buttons, text="Draft from lyrics text file…", command=self.load_lyrics).pack(side="left")
        ttk.Button(lyric_buttons, text="Align notes and lyrics…", command=self.align_lyrics).pack(side="left", padx=8)
        mode = ttk.Frame(frame)
        mode.grid(row=9, column=0, columnspan=3, sticky="w", pady=10)
        ttk.Label(mode, text="Guide renderer").pack(side="left")
        ttk.Combobox(mode, state="readonly", width=27, textvariable=self.device,
                     values=("CPU (tested)", "NVIDIA DirectML (experimental)")).pack(side="left", padx=8)
        ttk.Label(mode, text="Voice conversion uses CUDA.").pack(side="left")
        quality = ttk.Frame(frame)
        quality.grid(row=10, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Label(quality, text="Conversion steps").pack(side="left")
        ttk.Spinbox(quality, from_=4, to=100, textvariable=self.steps, width=5).pack(side="left", padx=(6, 20))
        ttk.Label(quality, text="Voice guidance (0–1)").pack(side="left")
        ttk.Spinbox(quality, from_=0, to=1, increment=0.1, textvariable=self.cfg, width=5).pack(side="left", padx=6)
        ttk.Label(quality, text="Pitch shift").pack(side="left")
        ttk.Spinbox(quality, from_=-12, to=12, textvariable=self.pitch, width=4).pack(side="left", padx=6)
        ttk.Checkbutton(quality, text="Save guide WAV", variable=self.save_guide).pack(side="left", padx=12)
        actions = ttk.Frame(frame)
        actions.grid(row=11, column=0, columnspan=3, sticky="w")
        self.generate = ttk.Button(actions, text="Generate vocal", command=self.start)
        self.generate.pack(side="left")
        self.play = ttk.Button(actions, text="Open output", command=self.open_output, state="disabled")
        self.play.pack(side="left", padx=8)
        ttk.Label(frame, textvariable=self.status, wraplength=750).grid(row=12, column=0, columnspan=3, sticky="w", pady=8)
        self.log = tk.Text(frame, height=7, wrap="word", state="disabled")
        self.log.grid(row=13, column=0, columnspan=3, sticky="nsew")
        frame.rowconfigure(13, weight=1)
        self.after(100, self.poll)

    def file_row(self, frame, row, label, var, types, save=False):
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Entry(frame, textvariable=var).grid(row=row, column=1, sticky="ew", pady=4)
        def choose():
            path = (filedialog.asksaveasfilename(parent=self, filetypes=types, defaultextension=".wav") if save
                    else filedialog.askopenfilename(parent=self, filetypes=types))
            if path:
                var.set(path)
        ttk.Button(frame, text="Browse…", command=choose).grid(row=row, column=2, padx=(8, 0))

    def inspect_tracks(self):
        try:
            midi = mido.MidiFile(self.midi.get())
            lines = []
            for i, track in enumerate(midi.tracks):
                notes = [m for m in track if m.type == "note_on" and m.velocity > 0]
                channels = sorted({m.channel + 1 for m in notes})
                lines.append(f"{i}: {track.name or '(unnamed)'} — {len(notes)} notes, channels {channels}")
            messagebox.showinfo("MIDI tracks", "\n".join(lines) + "\n\nChannel 10 is drums. Listen in a MIDI editor to identify the vocal.", parent=self)
        except Exception as exc:
            messagebox.showerror("Cannot inspect MIDI", str(exc), parent=self)

    def preview_selection(self):
        try:
            bpm, ticks, notes = load_score(Path(self.midi.get()), self.track.get(),
                                           self.notes.get(), self.start_note.get())
            seconds = notes[-1].end / ticks * 60 / bpm
            messagebox.showinfo("Selected passage",
                                f"{len(notes)} notes from note {self.start_note.get()} span about {seconds:.1f} seconds."
                                + (" Reduce the note count to stay within 30 seconds." if seconds > 30 else ""),
                                parent=self)
        except Exception as exc:
            messagebox.showerror("Cannot preview passage", str(exc), parent=self)

    def load_lyrics(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("Text", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            count = self.notes.get()
            if count < 1:
                raise ValueError("Choose a positive number of notes.")
            draft = draft_words(Path(path).read_text(encoding="utf-8-sig"), count)
            self.lyrics.delete("1.0", "end")
            self.lyrics.insert("1.0", draft)
            self.status.set("Draft loaded. Review the word-to-note alignment before generating.")
        except (OSError, ValueError, tk.TclError) as exc:
            messagebox.showerror("Cannot prepare lyrics", str(exc), parent=self)

    def align_lyrics(self):
        try:
            bpm, ticks, notes = load_score(Path(self.midi.get()), self.track.get(),
                                           self.notes.get(), self.start_note.get())
            if notes[-1].end / ticks * 60 / bpm > 30:
                raise ValueError("Selected notes exceed 30 seconds; reduce the note count.")
            current_tokens = self.lyrics.get("1.0", "end").split()
            LyricAlignmentDialog(self, notes, ticks, bpm, self.start_note.get(), current_tokens)
        except (ValueError, OSError, EOFError, tk.TclError) as exc:
            messagebox.showerror("Cannot align lyrics", str(exc), parent=self)

    def start(self):
        if self.running or self.parent.running:
            messagebox.showinfo("Busy", "Wait for the current conversion to finish.", parent=self)
            return
        try:
            midi, reference = Path(self.midi.get()), Path(self.reference.get())
            output_text = self.output.get().strip()
            output = Path(output_text).expanduser().resolve()
            if not self.midi.get().strip() or not midi.is_file():
                raise ValueError("Choose an existing MIDI file.")
            if not self.reference.get().strip() or not reference.is_file():
                raise ValueError("Choose an existing voice reference.")
            if not output_text or output.suffix.lower() != ".wav" or output.exists():
                raise ValueError("Choose a new output WAV filename.")
            guide_output = output.with_name(output.stem + "-guide.wav") if self.save_guide.get() else None
            if guide_output and guide_output.exists():
                raise ValueError("The matching guide WAV already exists. Choose a new output filename.")
            track, start_note, count = self.track.get(), self.start_note.get(), self.notes.get()
            steps, cfg, pitch = self.steps.get(), self.cfg.get(), self.pitch.get()
            tokens = self.lyrics.get("1.0", "end").split()
            if track < 0 or start_note < 0 or count < 1:
                raise ValueError("Choose a nonnegative track and start note, and a positive note count.")
            if len(tokens) != count:
                raise ValueError(f"Enter exactly {count} lyric tokens; found {len(tokens)}.")
            bpm, ticks, selected = load_score(midi, track, count, start_note)
            if selected[-1].end / ticks * 60 / bpm > 30:
                raise ValueError("Selected notes exceed 30 seconds; reduce the note count.")
            if not 4 <= steps <= 100 or not 0 <= cfg <= 1 or not -12 <= pitch <= 12:
                raise ValueError("Use 4–100 steps, guidance from 0 to 1, and pitch shift from -12 to 12.")
            if self.device.get() not in ("CPU (tested)", "NVIDIA DirectML (experimental)"):
                raise ValueError("Choose a guide renderer. DirectML failed on this machine in the initial test.")
            if not (ROOT / "vendor/openutau-mcp/bin/ou-render.exe").is_file():
                raise ValueError("The local OpenUtau renderer is not installed; see the MIDI setup in README.md.")
        except (ValueError, OSError, EOFError, tk.TclError) as exc:
            messagebox.showerror("Check your settings", str(exc), parent=self)
            return
        self.running = self.parent.running = True
        self.generate.configure(state="disabled")
        self.play.configure(state="disabled")
        self.status.set("Generating the guide and converting the voice…")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        device = "cpu" if self.device.get().startswith("CPU") else "directml"
        def worker():
            temp_name = None
            try:
                data = ROOT / "data"
                data.mkdir(exist_ok=True)
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".txt", dir=data, delete=False) as temp:
                    temp_name = temp.name
                    temp.write(" ".join(tokens))
                cmd = [sys.executable, str(ROOT / "midi_song.py"), "--midi", str(midi.resolve()),
                       "--lyrics", temp_name, "--track", str(track), "--start-note", str(start_note),
                       "--notes", str(count),
                       "--reference", str(reference.resolve()), "--output", str(output),
                       "--singer", "Chiaki", "--phonemizer", PHONEMIZER, "--guide-device", device,
                       "--steps", str(steps), "--cfg", str(cfg), "--semitones", str(pitch)]
                if guide_output:
                    cmd += ["--guide-output", str(guide_output)]
                env = os.environ.copy()
                env["PYTHONUNBUFFERED"] = "1"
                proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for line in proc.stdout:
                    self.events.put(("log", line))
                self.events.put(("done", (proc.wait(), output)))
            except Exception as exc:
                self.events.put(("error", str(exc)))
            finally:
                if temp_name:
                    Path(temp_name).unlink(missing_ok=True)
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "log":
                    self.log.configure(state="normal")
                    self.log.insert("end", value)
                    self.log.see("end")
                    self.log.configure(state="disabled")
                else:
                    self.running = self.parent.running = False
                    self.generate.configure(state="normal")
                    if kind == "done" and value[0] == 0 and value[1].is_file():
                        self.last_output = value[1]
                        self.play.configure(state="normal")
                        self.status.set(f"Saved: {value[1]}")
                    else:
                        self.status.set("Generation failed. See the log below.")
                        if kind == "error":
                            self.status.set(f"Generation failed: {value}")
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def open_output(self):
        if self.last_output and self.last_output.is_file():
            os.startfile(self.last_output)

    def close_window(self):
        if self.running:
            messagebox.showinfo("Generation in progress", "Please wait for generation to finish.", parent=self)
        else:
            self.destroy()
