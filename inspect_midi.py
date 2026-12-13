"""List MIDI tracks to help choose a vocal melody."""
import argparse
from collections import Counter
import mido


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("midi")
    args = parser.parse_args()
    midi = mido.MidiFile(args.midi)
    print(f"{len(midi.tracks)} tracks; {midi.ticks_per_beat} ticks/beat; {midi.length:.1f} seconds")
    for i, track in enumerate(midi.tracks):
        notes = [m for m in track if m.type == "note_on" and m.velocity > 0]
        channels = Counter(m.channel + 1 for m in notes)
        programs = [f"ch{m.channel + 1}: GM {m.program + 1}" for m in track if m.type == "program_change"]
        print(f"{i}: {track.name or '(unnamed)'}; notes={len(notes)}; channels={dict(channels)}; programs={', '.join(programs) or '-'}")
    print("Choose the vocal melody by listening in a MIDI editor; channel 10 is drums.")


if __name__ == "__main__":
    main()
