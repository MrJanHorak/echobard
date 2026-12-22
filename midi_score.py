"""Read a single vocal melody and explicitly aligned lyric syllables from MIDI."""
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path

import mido


@dataclass(frozen=True)
class Note:
    pitch: int
    start: int
    end: int


def load_score(path: Path, track_index: int, max_notes: int | None = None,
               start_note: int = 0, return_origin: bool = False):
    midi = mido.MidiFile(path)
    if midi.type == 2 or midi.ticks_per_beat <= 0:
        raise ValueError("Only ordinary type 0 or 1 beat-based MIDI files are supported.")
    if not 0 <= track_index < len(midi.tracks):
        raise ValueError(f"Track must be between 0 and {len(midi.tracks) - 1}.")
    tempos = set()
    for track in midi.tracks:
        for msg in track:
            if msg.type == "set_tempo":
                tempos.add(msg.tempo)
    if len(tempos) > 1:
        raise ValueError("Tempo changes are not supported yet; export a constant-tempo MIDI.")
    bpm = mido.tempo2bpm(next(iter(tempos), 500000))
    active = defaultdict(deque)
    notes = []
    tick = 0
    for msg in midi.tracks[track_index]:
        tick += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            if msg.channel == 9:
                raise ValueError("The selected track contains drums; select a vocal melody track.")
            active[(msg.channel, msg.note)].append(tick)
        elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
            key = (msg.channel, msg.note)
            if active[key]:
                start = active[key].popleft()
                if tick > start:
                    notes.append(Note(msg.note, start, tick))
    if any(active.values()):
        raise ValueError("The MIDI track has notes without a note-off event.")
    notes.sort(key=lambda n: (n.start, n.pitch))
    if not notes:
        raise ValueError("The selected track contains no notes.")
    if start_note < 0 or start_note >= len(notes):
        raise ValueError(f"Start note must be between 0 and {len(notes) - 1}.")
    notes = notes[start_note:]
    if max_notes is not None:
        if max_notes < 1:
            raise ValueError("The number of notes must be positive.")
        if max_notes > len(notes):
            raise ValueError(f"Requested {max_notes} notes but only {len(notes)} remain from start note {start_note}.")
        notes = notes[:max_notes]
    # MIDI performances often contain tiny legato overlaps. Trim at most 1/16 beat;
    # larger overlaps need an explicit melody edit instead of silently dropping notes.
    for i, (previous, note) in enumerate(zip(notes, notes[1:])):
        if note.start < previous.end:
            if previous.end - note.start <= midi.ticks_per_beat / 16 and note.start > previous.start:
                notes[i] = Note(previous.pitch, previous.start, note.start)
            else:
                raise ValueError("The selected notes overlap. Export a monophonic melody or edit overlaps first.")
    origin = notes[0].start
    result = bpm, midi.ticks_per_beat, [Note(n.pitch, n.start - origin, n.end - origin) for n in notes]
    return (*result, origin) if return_origin else result


def aligned_notes(notes, ticks_per_beat, lyrics):
    # One explicit syllable per note; '+' extends the previous syllable.
    syllables = lyrics.split()
    if len(syllables) != len(notes):
        raise ValueError(f"Need exactly {len(notes)} lyric tokens (one per note); got {len(syllables)}.")
    if syllables[0] == "+":
        raise ValueError("The first lyric token cannot be a continuation (+).")
    return [{"lyric": syllable, "tone": str(note.pitch),
             "start": note.start / ticks_per_beat, "length": (note.end - note.start) / ticks_per_beat}
            for note, syllable in zip(notes, syllables)]


def build_ustx(bpm, notes, singer, phonemizer, lead_in_beats=1, gentle_vibrato=False):
    """Construct an OpenUtau project. Lyrics have already been aligned and checked."""
    resolution = 480
    result_notes = []
    for note in notes:
        if round(note["length"] * resolution) < 1:
            raise ValueError("A note is shorter than one OpenUtau tick; adjust the MIDI first.")
        result_notes.append({
            "position": round(note["start"] * resolution),
            "duration": round(note["length"] * resolution),
            "tone": int(note["tone"]), "lyric": note["lyric"],
            "pitch": {"data": [{"x": -25, "y": 0, "shape": "io"},
                                {"x": 25, "y": 0, "shape": "io"}], "snap_first": True},
            "vibrato": {"length": 50 if gentle_vibrato and note["length"] * 60 / bpm >= 0.45 else 0,
                        "period": 175, "depth": 15 if gentle_vibrato else 25, "in": 20 if gentle_vibrato else 10,
                        "out": 10, "shift": 0, "drift": 0, "vol_link": 0},
            "tuning": 0, "phoneme_expressions": [], "phoneme_overrides": []})
    end = max(n["position"] + n["duration"] for n in result_notes)
    return {"name": "EchoBard", "ustx_version": "0.10", "resolution": resolution,
            "bpm": bpm, "beat_per_bar": 4, "beat_unit": 4,
            "time_signatures": [{"bar_position": 0, "beat_per_bar": 4, "beat_unit": 4}],
            "tempos": [{"position": 0, "bpm": bpm}],
            "tracks": [{"singer": singer, "phonemizer": phonemizer, "renderer_settings": {},
                        "track_name": "voice", "track_color": "Blue", "mute": False,
                        "solo": False, "volume": 0, "pan": 0}],
            "voice_parts": [{"duration": end, "name": "voice", "comment": "", "track_no": 0,
                             "position": round(lead_in_beats * resolution), "notes": result_notes,
                             "curves": [], "masked_curves": []}], "wave_parts": []}
