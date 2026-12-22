"""MIDI and lyrics experiment for the EchoBard desktop application."""
import os
import copy
from pathlib import Path
import queue
import re
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import mido
from help_window import show_help
from lyric_alignment import LyricAlignmentDialog
from midi_score import load_score
from prepare_lyrics import draft_words
from song_project import load_project as read_project, save_project as write_project

ROOT = Path(__file__).resolve().parent
PHONEMIZER = "OpenUtau.Core.DiffSinger.DiffSingerEnglishPhonemizer"


class MidiWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("EchoBard — MIDI experiment")
        self.geometry("820x730")
        self.minsize(720, 640)
        self.protocol("WM_DELETE_WINDOW", self.close_window)
        self.events = queue.Queue()
        self.running = False
        self.last_guide = None
        self.guide_signature = None
        self.last_output = None
        self.last_song = None
        self.sections = []
        self.project_path = None
        self.midi, self.reference = tk.StringVar(), tk.StringVar(value=parent.reference.get())
        self.guide_output = tk.StringVar(value=str(ROOT / "outputs" / "midi-guide.wav"))
        self.output = tk.StringVar(value=str(ROOT / "outputs" / "midi-vocal.wav"))
        self.track, self.start_note, self.notes = tk.IntVar(value=0), tk.IntVar(value=0), tk.IntVar(value=8)
        self.steps, self.cfg = tk.IntVar(value=30), tk.DoubleVar(value=0.7)
        self.pitch = tk.IntVar(value=0)
        self.device = tk.StringVar(value="CPU (tested)")
        self.gentle_vibrato = tk.BooleanVar(value=False)
        self.shape_pitch = tk.BooleanVar(value=False)
        self.shape_strength = tk.DoubleVar(value=1.0)
        self.status = tk.StringVar(value="Choose a MIDI, align its lyrics, and select a guide renderer.")
        self.section_status = tk.StringVar(value="Converted sections: 0")
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text="MIDI + lyrics", font=("Segoe UI", 17, "bold")).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(frame, text="1. Choose a MIDI and melody track   →   2. Align lyrics   →   3. Render and listen\n4. Convert to your voice   →   5. Add sections and export", justify="left").grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 10))
        self.file_row(frame, 2, "MIDI file", self.midi, [("MIDI", "*.mid *.midi")])
        self.file_row(frame, 3, "Your voice", self.reference, [("Audio", "*.wav *.flac *.mp3 *.m4a")])
        self.file_row(frame, 4, "Guide WAV", self.guide_output, [("WAV", "*.wav")], save=True)
        self.file_row(frame, 5, "Converted WAV", self.output, [("WAV", "*.wav")], save=True)
        options = ttk.Frame(frame)
        options.grid(row=6, column=0, columnspan=3, sticky="w", pady=8)
        ttk.Label(options, text="Track (zero-based)").pack(side="left")
        ttk.Spinbox(options, from_=0, to=255, textvariable=self.track, width=5).pack(side="left", padx=6)
        ttk.Button(options, text="Inspect tracks", command=self.inspect_tracks).pack(side="left", padx=(0, 18))
        ttk.Label(options, text="Start note").pack(side="left")
        ttk.Spinbox(options, from_=0, to=10000, textvariable=self.start_note, width=5).pack(side="left", padx=6)
        ttk.Label(options, text="Notes").pack(side="left")
        ttk.Spinbox(options, from_=1, to=100, textvariable=self.notes, width=5).pack(side="left", padx=6)
        ttk.Button(options, text="Preview length", command=self.preview_selection).pack(side="left", padx=6)
        ttk.Label(frame, text="Lyrics: edit the draft to match notes; use + to extend a syllable.").grid(row=7, column=0, columnspan=3, sticky="w")
        self.lyrics = tk.Text(frame, height=4, wrap="word")
        self.lyrics.grid(row=8, column=0, columnspan=3, sticky="ew", pady=5)
        lyric_buttons = ttk.Frame(frame)
        lyric_buttons.grid(row=9, column=0, columnspan=3, sticky="w")
        ttk.Button(lyric_buttons, text="Draft from lyrics text file…", command=self.load_lyrics).pack(side="left")
        ttk.Button(lyric_buttons, text="Align notes and lyrics…", command=self.align_lyrics).pack(side="left", padx=8)
        ttk.Button(lyric_buttons, text="Save project", command=self.save_project).pack(side="left", padx=8)
        ttk.Button(lyric_buttons, text="Load project…", command=self.load_project).pack(side="left", padx=8)
        ttk.Button(lyric_buttons, text="Next section", command=self.next_section).pack(side="left", padx=8)
        mode = ttk.Frame(frame)
        mode.grid(row=10, column=0, columnspan=3, sticky="w", pady=10)
        ttk.Label(mode, text="Guide renderer").pack(side="left")
        ttk.Combobox(mode, state="readonly", width=27, textvariable=self.device,
                     values=("CPU (tested)", "NVIDIA DirectML (experimental)")).pack(side="left", padx=8)
        ttk.Checkbutton(mode, text="Gentle vibrato (experimental)", variable=self.gentle_vibrato).pack(side="left")
        ttk.Checkbutton(mode, text="Shape pitch (no vibrato)", variable=self.shape_pitch).pack(side="left", padx=8)
        ttk.Combobox(mode, textvariable=self.shape_strength, values=(0.5, 1.0, 1.5), state="readonly", width=4).pack(side="left")
        quality = ttk.Frame(frame)
        quality.grid(row=11, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Label(quality, text="Conversion steps").pack(side="left")
        ttk.Spinbox(quality, from_=4, to=100, textvariable=self.steps, width=5).pack(side="left", padx=(6, 20))
        ttk.Label(quality, text="Voice guidance (0–1)").pack(side="left")
        ttk.Spinbox(quality, from_=0, to=1, increment=0.1, textvariable=self.cfg, width=5).pack(side="left", padx=6)
        ttk.Label(quality, text="Pitch shift").pack(side="left")
        ttk.Spinbox(quality, from_=-12, to=12, textvariable=self.pitch, width=4).pack(side="left", padx=6)
        presets = ttk.Menubutton(quality, text="Try settings ▾")
        preset_menu = tk.Menu(presets, tearoff=False)
        for label, steps, guidance in (("Default: 30 steps, 0.7", 30, 0.7),
                                       ("More steps: 50, 0.7", 50, 0.7),
                                       ("Lower guidance: 30, 0.3", 30, 0.3)):
            preset_menu.add_command(label=label, command=lambda s=steps, g=guidance: self.set_conversion_preset(s, g))
        presets.configure(menu=preset_menu)
        presets.pack(side="left", padx=6)
        actions = ttk.Frame(frame)
        actions.grid(row=12, column=0, columnspan=3, sticky="w")
        self.render_button = ttk.Button(actions, text="Render guide", command=self.render_guide)
        self.render_button.pack(side="left")
        self.open_guide_button = ttk.Button(actions, text="Open guide", command=self.open_guide, state="disabled")
        self.open_guide_button.pack(side="left", padx=8)
        self.convert_button = ttk.Button(actions, text="Convert guide", command=self.convert_guide, state="disabled")
        self.convert_button.pack(side="left", padx=8)
        self.play = ttk.Button(actions, text="Open output", command=self.open_output, state="disabled")
        self.play.pack(side="left", padx=8)
        self.sections_button = ttk.Button(actions, text="Sections…", command=self.show_sections, state="disabled")
        self.sections_button.pack(side="left", padx=8)
        self.export_button = ttk.Button(actions, text="Export song", command=self.export_song, state="disabled")
        self.export_button.pack(side="left", padx=8)
        self.open_song_button = ttk.Button(actions, text="Open song", command=self.open_song, state="disabled")
        self.open_song_button.pack(side="left", padx=8)
        ttk.Button(actions, text="Help", command=lambda: show_help(self, "MIDI + lyrics")).pack(side="left", padx=8)
        ttk.Button(quality, text="Make louder copy…", command=self.louder_copy).pack(side="left", padx=8)
        ttk.Label(frame, textvariable=self.section_status, wraplength=750).grid(row=13, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Label(frame, textvariable=self.status, wraplength=750).grid(row=14, column=0, columnspan=3, sticky="w", pady=8)
        self.log = tk.Text(frame, height=7, wrap="word", state="disabled")
        self.log.grid(row=15, column=0, columnspan=3, sticky="nsew")
        frame.rowconfigure(15, weight=1)
        self.bind("<F1>", lambda event: show_help(self, "MIDI + lyrics"))
        self.saved_snapshot = self.project_snapshot()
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

    def set_conversion_preset(self, steps, guidance):
        self.steps.set(steps)
        self.cfg.set(guidance)
        self.status.set("Settings selected. Use a new Converted WAV filename to compare results.")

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

    def project_settings(self):
        return {"midi": self.midi.get(), "reference": self.reference.get(),
                "guide_output": self.guide_output.get(), "output": self.output.get(),
                "track": self.track.get(), "start_note": self.start_note.get(), "notes": self.notes.get(),
                "lyrics": self.lyrics.get("1.0", "end").strip(), "device": self.device.get(),
                "steps": self.steps.get(), "cfg": self.cfg.get(), "pitch": self.pitch.get(),
                "gentle_vibrato": self.gentle_vibrato.get(), "shape_pitch": self.shape_pitch.get(),
                "shape_strength": self.shape_strength.get()}

    def project_snapshot(self):
        variables = (self.midi, self.reference, self.guide_output, self.output, self.track,
                     self.start_note, self.notes, self.device, self.steps, self.cfg, self.pitch, self.gentle_vibrato,
                     self.shape_pitch, self.shape_strength)
        return (tuple(self.tk.globalgetvar(str(v)) for v in variables),
                self.lyrics.get("1.0", "end-1c"), copy.deepcopy(self.sections),
                str(self.last_guide) if self.last_guide else None, self.guide_signature)

    def confirm_unsaved(self):
        if self.project_snapshot() == self.saved_snapshot:
            return True
        answer = messagebox.askyesnocancel("Unsaved project", "Save your changes before continuing?",
                                           parent=self)
        if answer is None:
            return False
        return self.save_project() if answer else True

    def save_project(self):
        if self.running:
            messagebox.showinfo("Busy", "Wait for the current job to finish before saving.", parent=self)
            return False
        data_dir = ROOT / "data"
        data_dir.mkdir(exist_ok=True)
        path = self.project_path or filedialog.asksaveasfilename(
            parent=self, initialdir=data_dir, defaultextension=".echobard.json",
            filetypes=[("EchoBard song project", "*.echobard.json")])
        if not path:
            return False
        try:
            rendered = ({"path": str(self.last_guide), "signature": self.guide_signature}
                        if self.last_guide and self.guide_signature else None)
            write_project(Path(path), self.project_settings(), self.sections, rendered)
            self.project_path = Path(path)
            self.saved_snapshot = self.project_snapshot()
            self.status.set(f"Project saved: {path}")
            return True
        except (ValueError, OSError, TypeError, tk.TclError) as exc:
            messagebox.showerror("Cannot save project", str(exc), parent=self)
            return False

    def load_project(self):
        if self.running:
            messagebox.showinfo("Busy", "Wait for the current job to finish before loading.", parent=self)
            return
        path = filedialog.askopenfilename(parent=self, initialdir=ROOT / "data",
                                          filetypes=[("EchoBard song project", "*.echobard.json")])
        if not path:
            return
        if not self.confirm_unsaved():
            return
        try:
            payload = read_project(Path(path))
            settings = payload["settings"]
            self.gentle_vibrato.set(settings.get("gentle_vibrato", False))
            self.shape_pitch.set(settings.get("shape_pitch", False))
            self.shape_strength.set(settings.get("shape_strength", 1.0))
            for variable, key in ((self.midi, "midi"), (self.reference, "reference"),
                                  (self.guide_output, "guide_output"), (self.output, "output"),
                                  (self.track, "track"), (self.start_note, "start_note"),
                                  (self.notes, "notes"), (self.device, "device"),
                                  (self.steps, "steps"), (self.cfg, "cfg"), (self.pitch, "pitch")):
                variable.set(settings[key])
            self.lyrics.delete("1.0", "end")
            self.lyrics.insert("1.0", settings["lyrics"])
            self.sections = payload["sections"]
            self.project_path = Path(path)
            self.last_guide = self.guide_signature = self.last_output = self.last_song = None
            rendered = payload.get("rendered_guide")
            if isinstance(rendered, dict) and isinstance(rendered.get("signature"), list):
                signature = rendered["signature"]
                if len(signature) in (9, 10, 11, 12) and isinstance(signature[6], list):
                    if len(signature) == 9:
                        signature.append(False)
                    if len(signature) == 10:
                        signature.append(False)
                    if len(signature) == 11:
                        signature.append(1.0)
                    signature[6] = tuple(signature[6])
                    guide = Path(rendered.get("path", ""))
                    try:
                        if guide.is_file() and self.selection()[-1] == tuple(signature):
                            self.last_guide, self.guide_signature = guide, tuple(signature)
                    except (ValueError, OSError, EOFError, tk.TclError):
                        pass
            if self.sections:
                latest = Path(self.sections[-1]["voice_wav"])
                self.last_output = latest if latest.is_file() else None
            self.open_guide_button.configure(state="normal" if self.last_guide else "disabled")
            self.convert_button.configure(state="normal" if self.last_guide else "disabled")
            self.play.configure(state="normal" if self.last_output else "disabled")
            self.open_song_button.configure(state="disabled")
            self.update_section_status()
            self.saved_snapshot = self.project_snapshot()
            self.status.set(f"Project loaded: {path}")
        except (ValueError, OSError, KeyError, TypeError, tk.TclError) as exc:
            messagebox.showerror("Cannot load project", str(exc), parent=self)

    def update_section_status(self):
        count = len(self.sections)
        self.section_status.set(f"Converted sections: {count}. Save project to keep the list between sessions.")
        state = "normal" if count else "disabled"
        self.sections_button.configure(state=state)
        self.export_button.configure(state=state)

    def show_sections(self):
        from section_window import SectionWindow
        SectionWindow(self)

    def next_section(self):
        if self.running or self.parent.running:
            messagebox.showinfo("Busy", "Wait for the current job to finish.", parent=self)
            return
        try:
            if not self.midi.get().strip():
                raise ValueError("Choose a MIDI file first.")
            new_start = self.start_note.get() + self.notes.get()
            if new_start < 1:
                raise ValueError("Choose a positive note count first.")
            for variable in (self.guide_output, self.output):
                path = Path(variable.get())
                base = re.sub(r"-n\d+$", "", path.stem)
                variable.set(str(path.with_name(f"{base}-n{new_start}.wav")))
            self.start_note.set(new_start)
            self.lyrics.delete("1.0", "end")
            self.last_guide = self.guide_signature = self.last_output = None
            self.open_guide_button.configure(state="disabled")
            self.convert_button.configure(state="disabled")
            self.play.configure(state="disabled")
            self.status.set(f"Section starts at note {new_start}. Align its lyrics, then render a new guide.")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Cannot advance", str(exc), parent=self)

    def selection(self):
        midi = Path(self.midi.get().strip()).expanduser()
        if not self.midi.get().strip() or not midi.is_file():
            raise ValueError("Choose an existing MIDI file.")
        track, start_note, count = self.track.get(), self.start_note.get(), self.notes.get()
        tokens = self.lyrics.get("1.0", "end").split()
        if track < 0 or start_note < 0 or count < 1:
            raise ValueError("Choose a nonnegative track and start note, and a positive note count.")
        if len(tokens) != count:
            raise ValueError(f"Enter exactly {count} lyric tokens; found {len(tokens)}.")
        if tokens[0] == "+":
            raise ValueError("The first note cannot continue a previous syllable.")
        bpm, ticks, selected = load_score(midi, track, count, start_note)
        if selected[-1].end / ticks * 60 / bpm > 30:
            raise ValueError("Selected notes exceed 30 seconds; reduce the note count.")
        if self.device.get() not in ("CPU (tested)", "NVIDIA DirectML (experimental)"):
            raise ValueError("Choose a guide renderer. DirectML failed on this machine in the initial test.")
        if self.gentle_vibrato.get() and self.shape_pitch.get():
            raise ValueError("Choose pitch shaping or gentle vibrato, not both.")
        if self.shape_strength.get() not in (0.5, 1.0, 1.5):
            raise ValueError("Choose a pitch shaping strength of 0.5, 1.0 or 1.5.")
        midi = midi.resolve()
        stat = midi.stat()
        signature = (str(midi), stat.st_mtime_ns, stat.st_size, track, start_note, count,
                     tuple(tokens), self.device.get(), str(Path(self.guide_output.get()).expanduser().resolve()),
                     self.gentle_vibrato.get(), self.shape_pitch.get(), self.shape_strength.get())
        return midi, track, start_note, count, tokens, signature

    def render_guide(self):
        if self.running or self.parent.running:
            messagebox.showinfo("Busy", "Wait for the current job to finish.", parent=self)
            return
        try:
            midi, track, start_note, count, tokens, signature = self.selection()
            guide_text = self.guide_output.get().strip()
            guide = Path(guide_text).expanduser().resolve()
            if not guide_text or guide.suffix.lower() != ".wav" or guide.exists() or guide == midi:
                raise ValueError("Choose a new Guide WAV filename ending in .wav.")
            if not (ROOT / "vendor/openutau-mcp/bin/ou-render.exe").is_file():
                raise ValueError("The local OpenUtau renderer is not installed; see README.md.")
            data = ROOT / "data"
            data.mkdir(exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".txt", dir=data, delete=False) as temp:
                temp.write(" ".join(tokens))
                temp_name = Path(temp.name)
        except (ValueError, OSError, EOFError, tk.TclError) as exc:
            messagebox.showerror("Check your settings", str(exc), parent=self)
            return
        device = "cpu" if self.device.get().startswith("CPU") else "directml"
        cmd = [sys.executable, str(ROOT / "midi_song.py"), "--midi", str(midi),
               "--lyrics", str(temp_name), "--track", str(track), "--start-note", str(start_note),
               "--notes", str(count), "--singer", "Chiaki", "--phonemizer", PHONEMIZER,
               "--guide-device", device, "--guide-output", str(guide), "--guide-only"]
        if self.gentle_vibrato.get():
            cmd.append("--gentle-vibrato")
        if self.shape_pitch.get():
            cmd.extend(["--shape-pitch", "--shape-strength", str(self.shape_strength.get())])
        self.last_guide = self.guide_signature = None
        self.last_output = None
        self.open_guide_button.configure(state="disabled")
        self.play.configure(state="disabled")
        self._run_command(cmd, "guide", guide, signature, temp_name)

    def convert_guide(self):
        if self.running or self.parent.running:
            messagebox.showinfo("Busy", "Wait for the current job to finish.", parent=self)
            return
        try:
            if not self.last_guide or not self.last_guide.is_file():
                raise ValueError("Render and listen to a guide first.")
            midi, track, start_note, count, tokens, signature = self.selection()
            if signature != self.guide_signature:
                raise ValueError("The MIDI, lyrics, or guide settings changed. Render a new guide before converting.")
            stat = midi.stat()
            if self.sections:
                first = self.sections[0]
                if (first.get("midi") != str(midi) or first.get("track") != track
                        or first.get("midi_size") != stat.st_size
                        or first.get("midi_mtime_ns") != stat.st_mtime_ns):
                    raise ValueError("These sections belong to another MIDI or track. Export or load that project first.")
            reference = Path(self.reference.get().strip()).expanduser()
            if not self.reference.get().strip() or not reference.is_file():
                raise ValueError("Choose an existing voice reference.")
            output_text = self.output.get().strip()
            output = Path(output_text).expanduser().resolve()
            if not output_text or output.suffix.lower() != ".wav" or output.exists() or output == self.last_guide:
                raise ValueError("Choose a new Converted WAV filename ending in .wav.")
            steps, cfg, pitch = self.steps.get(), self.cfg.get(), self.pitch.get()
            if not 4 <= steps <= 100 or not 0 <= cfg <= 1 or not -12 <= pitch <= 12:
                raise ValueError("Use 4–100 steps, guidance from 0 to 1, and pitch shift from -12 to 12.")
        except (ValueError, OSError, EOFError, tk.TclError) as exc:
            messagebox.showerror("Check your settings", str(exc), parent=self)
            return
        cmd = [sys.executable, str(ROOT / "convert.py"), "--guide", str(self.last_guide),
               "--reference", str(reference.resolve()), "--output", str(output),
               "--steps", str(steps), "--cfg", str(cfg), "--semitones", str(pitch)]
        checkpoint, config = ROOT / "models/manual/singing.pth", ROOT / "models/manual/singing.yml"
        if checkpoint.is_file() and config.is_file():
            cmd += ["--checkpoint", str(checkpoint), "--config", str(config)]
        bpm, ticks, _, origin = load_score(midi, track, count, start_note, return_origin=True)
        section = {"midi": str(midi), "midi_size": stat.st_size, "midi_mtime_ns": stat.st_mtime_ns,
                   "track": track, "start_note": start_note, "note_count": count,
                   "lyrics": " ".join(tokens), "guide_wav": str(self.last_guide), "voice_wav": str(output),
                   "start_seconds": origin / ticks * 60 / bpm, "lead_in_seconds": 60 / bpm}
        self.last_output = None
        self.play.configure(state="disabled")
        self._run_command(cmd, "conversion", output, section)

    def export_song(self):
        if self.running or self.parent.running:
            messagebox.showinfo("Busy", "Wait for the current job to finish.", parent=self)
            return
        if not self.sections:
            messagebox.showinfo("No sections", "Convert a MIDI section first.", parent=self)
            return
        name = filedialog.asksaveasfilename(parent=self, initialdir=ROOT / "outputs", defaultextension=".wav",
                                            filetypes=[("WAV audio", "*.wav")])
        if not name:
            return
        output = Path(name).resolve()
        if output.suffix.lower() != ".wav" or output.exists():
            messagebox.showerror("Choose a new file", "Choose a new song WAV filename.", parent=self)
            return
        temp_name = None
        try:
            data = ROOT / "data"
            data.mkdir(exist_ok=True)
            with tempfile.NamedTemporaryFile(suffix=".echobard.json", dir=data, delete=False) as temp:
                temp_name = Path(temp.name)
            write_project(temp_name, self.project_settings(), list(self.sections))
        except (ValueError, OSError, TypeError, tk.TclError) as exc:
            if temp_name:
                temp_name.unlink(missing_ok=True)
            messagebox.showerror("Cannot export song", str(exc), parent=self)
            return
        cmd = [sys.executable, str(ROOT / "assemble_song.py"), "--project", str(temp_name), "--output", str(output)]
        self.last_song = None
        self.open_song_button.configure(state="disabled")
        self._run_command(cmd, "assembly", output, temp_name=temp_name)

    def _run_command(self, cmd, kind, expected, metadata=None, temp_name=None):
        self.running = self.parent.running = True
        self.render_button.configure(state="disabled")
        self.convert_button.configure(state="disabled")
        self.status.set({"guide": "Rendering guide…", "conversion": "Converting guide to your voice…",
                         "assembly": "Joining converted sections…"}[kind])
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

        def worker():
            try:
                env = os.environ.copy()
                env["PYTHONUNBUFFERED"] = "1"
                proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for line in proc.stdout:
                    self.events.put(("log", line))
                self.events.put(("done", (kind, proc.wait(), expected, metadata)))
            except Exception as exc:
                self.events.put(("error", (kind, str(exc))))
            finally:
                if temp_name:
                    temp_name.unlink(missing_ok=True)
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
                    self.render_button.configure(state="normal")
                    if kind == "done" and value[1] == 0 and value[2].is_file():
                        if value[0] == "guide":
                            self.last_guide, self.guide_signature = value[2], value[3]
                            self.open_guide_button.configure(state="normal")
                            self.status.set(f"Guide saved: {value[2]}. Listen, then choose Convert guide.")
                        elif value[0] == "conversion":
                            self.last_output = value[2]
                            self.play.configure(state="normal")
                            section = value[3]
                            self.sections = [item for item in self.sections
                                             if (item.get("start_note"), item.get("note_count"))
                                             != (section["start_note"], section["note_count"])]
                            self.sections.append(section)
                            self.sections.sort(key=lambda item: item["start_note"])
                            self.update_section_status()
                            self.status.set(f"Converted vocal saved: {value[2]}")
                        else:
                            self.last_song = value[2]
                            self.open_song_button.configure(state="normal")
                            self.status.set(f"Song vocal saved: {value[2]}")
                    else:
                        self.status.set("Job failed. See the log below.")
                        if kind == "error":
                            self.log.configure(state="normal")
                            self.log.insert("end", value[1] + "\n")
                            self.log.configure(state="disabled")
                    self.convert_button.configure(state="normal" if self.last_guide and self.last_guide.is_file() else "disabled")
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def open_output(self):
        if self.last_output and self.last_output.is_file():
            os.startfile(self.last_output)

    def open_guide(self):
        if self.last_guide and self.last_guide.is_file():
            os.startfile(self.last_guide)

    def open_song(self):
        if self.last_song and self.last_song.is_file():
            os.startfile(self.last_song)

    def louder_copy(self):
        source = self.last_song or self.last_output
        if not source or not source.is_file():
            messagebox.showinfo("No vocal yet", "Convert a section or export a song first.", parent=self)
            return
        name = filedialog.asksaveasfilename(parent=self, initialdir=ROOT / "outputs",
                                            initialfile=source.stem + "-louder.wav",
                                            defaultextension=".wav", filetypes=[("WAV audio", "*.wav")])
        if not name:
            return
        try:
            from listening_copy import make_listening_copy
            make_listening_copy(source, name)
            self.status.set(f"Louder listening copy saved: {name}")
            os.startfile(name)
        except (ValueError, OSError, RuntimeError) as exc:
            messagebox.showerror("Cannot make listening copy", str(exc), parent=self)

    def close_window(self):
        if self.running:
            messagebox.showinfo("Generation in progress", "Please wait for generation to finish.", parent=self)
        elif self.confirm_unsaved():
            self.destroy()
