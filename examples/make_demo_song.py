"""Create a short original two-section MIDI and matching lyric files in data/."""
from pathlib import Path

import mido


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PITCHES = (55, 57, 59, 60, 59, 57, 55, 57,
           55, 57, 59, 62, 60, 59, 57, 55)
LYRICS = ("I see the sun shine bright to day",
          "We sing a new song through the night")


def main():
    DATA.mkdir(exist_ok=True)
    midi_path = DATA / "demo-song.mid"
    lyric_paths = (DATA / "demo-lyrics-1.txt", DATA / "demo-lyrics-2.txt")
    if midi_path.exists() or any(path.exists() for path in lyric_paths):
        raise FileExistsError("Demo files already exist in data/. Move them before regenerating.")
    midi = mido.MidiFile(type=1, ticks_per_beat=480)
    tempo = mido.MidiTrack()
    tempo.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(100)))
    midi.tracks.append(tempo)
    melody = mido.MidiTrack()
    melody.append(mido.MetaMessage("track_name", name="vocal melody"))
    melody.append(mido.Message("program_change", channel=0, program=53))
    for index, pitch in enumerate(PITCHES):
        melody.append(mido.Message("note_on", channel=0, note=pitch, velocity=80,
                                   time=0 if index == 0 else 80))
        melody.append(mido.Message("note_off", channel=0, note=pitch, velocity=0, time=400))
    midi.tracks.append(melody)
    midi.save(midi_path)
    for path, lyrics in zip(lyric_paths, LYRICS):
        path.write_text(lyrics + "\n", encoding="utf-8")
    print(f"Created {midi_path} and two eight-note lyric files in {DATA}.")


if __name__ == "__main__":
    main()
