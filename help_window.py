"""In-app instructions for the two EchoBard workflows."""
import tkinter as tk
from tkinter import ttk


TOPICS = (
    ("Start here", """EchoBard makes a short vocal sound closer to a recording of your voice.

You can start with an isolated recording of someone singing, or use MIDI and lyrics to synthesize a guide vocal without singing it yourself. Both workflows save a vocal WAV. They do not add accompaniment.

Choose short, clean inputs for the first try. Your voice recording can be clean speech; 10–30 seconds without music or long silence is a useful reference. A speaking reference may sound less like you on high singing notes.

Every output needs a new .wav filename. EchoBard will not overwrite an existing file. Use the buttons below to open finished audio in your default player.

Press F1 from either window to reopen these instructions."""),
    ("Recorded guide", """1. Choose Guide vocal: a short, isolated sung recording without backing music.

2. Choose Your voice: a clear recording of your speaking or singing voice.

3. Choose a new Output WAV filename. Start with Pitch shift 0 and Quality steps 30.

4. Select Convert. When the status says Saved, select Open output and listen.

The guide supplies melody, words, and timing. Pitch shift transposes the result, so it also changes the song's key. Quality steps affect processing time. If the guide is quiet or unclear, prepare a cleaner guide before conversion."""),
    ("MIDI + lyrics", """1. Choose a MIDI file. Select Inspect tracks and find a single-note melody track. Track numbers and Start note begin at 0. Notes is the number of notes to sing from that point. Start with about 8 notes and use Preview length; each passage must be at most 30 seconds.

2. Add one sung syllable per selected note. A whole one-syllable word can occupy one note. Split a longer word across notes when its syllables change. Enter + on a note that continues the preceding syllable. Rests need no lyric entry.

3. Draft from lyrics text file takes the first words as a rough starting point. Align notes and lyrics shows each note's pitch and timing so you can correct the rows. MIDI does not contain word placement, so this review is manual.

4. Choose CPU (tested) for Guide renderer on this laptop. Select a new Guide WAV filename, then Render guide and Open guide. Fix unclear words and render to another new filename.

5. When the guide sounds right, choose Your voice and a new Converted WAV filename. Select Convert guide, then Open output. Conversion uses the NVIDIA GPU. If you close this window, the main window can convert the saved guide later."""),
    ("Longer MIDI song", """After converting the first short MIDI passage, select Save project. The project file remembers your settings, lyrics, and converted sections. It stores paths to WAVs, so keep those files in place. Projects default to the private data folder.

Select Next section to advance the start note and make new guide and converted filenames. Align that passage's words to its notes, render and listen to the guide, then convert it. Repeat with passages of at most 30 seconds.

Sections lets you listen to or remove a converted passage. Export song joins the sections at their original MIDI times, with silence where the MIDI has no converted vocal. It saves a new vocal-only WAV. Save project again after adding or removing sections; Load project restores the list later.

Transitions can have small timing differences because voice conversion changes pronunciation. Edit the joined vocal in an audio editor if needed. Start with the original example described in README.md if you want a small two-section practice song."""),
    ("Problems & limits", """Unclear words in the guide: check the melody track, note lengths, syllable rows, and + continuations. Voice conversion cannot repair words that the guide never pronounced clearly.

Clear guide but unclear converted vocal: try a cleaner voice reference or a different Voice guidance setting. High notes can sound unlike your speaking voice.

Try settings offers three conversion combinations: default (30 steps, 0.7 guidance), more steps (50, 0.7), and lower guidance (30, 0.3). Use the same guide and a new Converted WAV for each. Listen for both clear words and a natural voice; results vary and more steps take longer. The guide is unchanged.

Gentle vibrato is an experimental guide option. It adds a small pitch movement near the end of longer notes. Change it before rendering, then use a new guide WAV and compare the guide and converted result. It may sound more expressive, or may make words or pitch less clear.

Shape pitch (no vibrato) is a separate experimental guide option. It adjusts transitions and phrase starts and ends, with small pitch fluctuations and no vibrato. Use connected notes to try transitions. Turn off Gentle vibrato, render a new guide, and compare both guide and converted vocal for clear words and naturalness.

The number beside Shape pitch controls its strength: 0.5 is gentler, 1.0 is the original, and 1.5 is stronger. Each setting needs a newly rendered guide and a new converted WAV. Listen for clear lyrics as well as a natural sound.

Quiet output: after converting a section or exporting a song, select Make louder copy. It saves and opens a separate WAV; listen for amplified background noise.

Existing output file: choose a new filename. Generated audio, recordings, models, and downloads stay in ignored folders outside Git.

On this 4 GB RTX 3050, CPU guide rendering and NVIDIA voice conversion have worked for short clips. The experimental NVIDIA DirectML guide renderer failed locally. MIDI requires a monophonic, constant-tempo melody. Convert short passages and join them with Export song. Run setup.ps1 -CheckOnly if a dependency is missing.

For installation and detailed troubleshooting, open README.md in the project folder."""),
)


class HelpWindow(tk.Toplevel):
    def __init__(self, parent, topic="Start here"):
        super().__init__(parent)
        self.title("EchoBard help")
        self.geometry("660x540")
        self.minsize(520, 400)
        self.transient(parent)
        panel = ttk.Frame(self, padding=12)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="How to use EchoBard", font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(0, 8))
        self.tabs = ttk.Notebook(panel)
        self.tabs.pack(fill="both", expand=True)
        for title, instructions in TOPICS:
            page = ttk.Frame(self.tabs, padding=8)
            text = tk.Text(page, wrap="word", relief="flat", font=("Segoe UI", 10), padx=8, pady=8)
            scroll = ttk.Scrollbar(page, orient="vertical", command=text.yview)
            text.configure(yscrollcommand=scroll.set)
            text.insert("1.0", instructions)
            text.configure(state="disabled")
            text.pack(side="left", fill="both", expand=True)
            scroll.pack(side="right", fill="y")
            self.tabs.add(page, text=title)
        self.select_topic(topic)
        ttk.Button(panel, text="Close", command=self.destroy).pack(anchor="e", pady=(8, 0))

    def select_topic(self, topic):
        titles = [title for title, _ in TOPICS]
        self.tabs.select(titles.index(topic) if topic in titles else 0)


def show_help(parent, topic="Start here"):
    for child in parent.winfo_children():
        if isinstance(child, HelpWindow) and child.winfo_exists():
            child.select_topic(topic)
            child.lift()
            return child
    return HelpWindow(parent, topic)
