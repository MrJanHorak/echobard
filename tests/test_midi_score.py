import tempfile
import copy
import unittest
from pathlib import Path

import mido

from midi_score import aligned_notes, build_ustx, load_score
from midi_song import remove_vibrato_after_tuning
from prepare_lyrics import draft_words


class ScoreTests(unittest.TestCase):
    def test_pitch_shaping_removes_vibrato_and_checks_score(self):
        notes = [{"lyric": "sun", "tone": "60", "start": 0, "length": 1}]
        original = build_ustx(100, notes, "singer", "english")
        tuned = copy.deepcopy(original)
        note = tuned["voice_parts"][0]["notes"][0]
        note["vibrato"]["length"] = 50
        note["pitch"]["data"][0]["y"] = -3
        remove_vibrato_after_tuning(original, tuned)
        self.assertEqual(note["vibrato"]["length"], 0)
        self.assertEqual(note["pitch"]["data"][0]["y"], -3)
        note["lyric"] = "changed"
        with self.assertRaisesRegex(ValueError, "notes or lyrics"):
            remove_vibrato_after_tuning(original, tuned)

    def test_pitch_strength_preserves_transition_start_and_scales_variation(self):
        notes = [{"lyric": "sun", "tone": "60", "start": 0, "length": 1}]
        original = build_ustx(100, notes, "singer", "english")
        tuned = copy.deepcopy(original)
        note = tuned["voice_parts"][0]["notes"][0]
        note["pitch"]["data"] = [{"x": -100, "y": -20}, {"x": -50, "y": -12}, {"x": 50, "y": 2}]
        tuned["voice_parts"][0]["curves"] = [{"abbr": "pitd", "ys": [4, -4]}]
        gentle = remove_vibrato_after_tuning(original, copy.deepcopy(tuned), 0.5)["voice_parts"][0]
        strong = remove_vibrato_after_tuning(original, copy.deepcopy(tuned), 1.5)["voice_parts"][0]
        self.assertEqual(gentle["notes"][0]["pitch"]["data"][0]["y"], -20)
        self.assertEqual(strong["notes"][0]["pitch"]["data"][0]["y"], -20)
        self.assertEqual(gentle["notes"][0]["pitch"]["data"][1]["y"], -11)
        self.assertEqual(strong["notes"][0]["pitch"]["data"][1]["y"], -13)
        self.assertEqual(gentle["curves"][0]["ys"], [2, -2])

    def test_optional_vibrato_keeps_lyrics_and_note_timing(self):
        notes = [{"lyric": "sun", "tone": "60", "start": 0, "length": 1},
                 {"lyric": "shine", "tone": "62", "start": 1, "length": 0.25}]
        plain = build_ustx(100, notes, "singer", "english")["voice_parts"][0]["notes"]
        expressive = build_ustx(100, notes, "singer", "english", gentle_vibrato=True)["voice_parts"][0]["notes"]
        self.assertEqual([(x["lyric"], x["position"], x["duration"]) for x in plain],
                         [(x["lyric"], x["position"], x["duration"]) for x in expressive])
        self.assertEqual([x["vibrato"]["length"] for x in expressive], [50, 0])

    def make_midi(self, events):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "test.mid"
        mid = mido.MidiFile(ticks_per_beat=480)
        mid.tracks.append(mido.MidiTrack(events))
        mid.save(path)
        return path

    def test_alignment_preserves_gaps_and_trims_small_legato(self):
        midi = self.make_midi([mido.Message("note_on", note=60, velocity=70, time=240),
                               mido.Message("note_on", note=62, velocity=70, time=470),
                               mido.Message("note_off", note=60, time=10),
                               mido.Message("note_off", note=62, time=230),
                               mido.Message("note_on", note=64, velocity=70, time=120),
                               mido.Message("note_off", note=64, time=240)])
        bpm, ticks, notes = load_score(midi, 0)
        aligned = aligned_notes(notes, ticks, "one two three")
        self.assertEqual(notes[0].start, 0)
        self.assertEqual(notes[0].end, notes[1].start)
        self.assertGreater(notes[2].start, notes[1].end)
        doc = build_ustx(bpm, aligned, "singer", "english")
        self.assertEqual([x["lyric"] for x in doc["voice_parts"][0]["notes"]], ["one", "two", "three"])

    def test_rejects_chords_and_mismatched_lyrics(self):
        midi = self.make_midi([mido.Message("note_on", note=60, velocity=70),
                               mido.Message("note_on", note=64, velocity=70, time=10),
                               mido.Message("note_off", note=60, time=300),
                               mido.Message("note_off", note=64, time=10)])
        with self.assertRaisesRegex(ValueError, "overlap"):
            load_score(midi, 0)
        bpm, ticks, notes = load_score(midi, 0, 1)
        with self.assertRaisesRegex(ValueError, "exactly 1"):
            aligned_notes(notes, ticks, "one two")

    def test_rejects_tempo_changes_and_removes_section_headings(self):
        midi = self.make_midi([mido.MetaMessage("set_tempo", tempo=500000),
                               mido.Message("note_on", note=60, velocity=70),
                               mido.MetaMessage("set_tempo", tempo=600000, time=240),
                               mido.Message("note_off", note=60, time=240)])
        with self.assertRaisesRegex(ValueError, "Tempo changes"):
            load_score(midi, 0)
        self.assertEqual(draft_words("[Verse]\nBright stars shine\n[Chorus]", 2), "Bright stars")

    def test_selects_later_passage_and_resets_its_timing(self):
        midi = self.make_midi([mido.Message("note_on", note=60, velocity=70),
                               mido.Message("note_off", note=60, time=240),
                               mido.Message("note_on", note=62, velocity=70, time=240),
                               mido.Message("note_off", note=62, time=240),
                               mido.Message("note_on", note=64, velocity=70, time=120),
                               mido.Message("note_off", note=64, time=240)])
        _, _, notes = load_score(midi, 0, max_notes=2, start_note=1)
        self.assertEqual([note.pitch for note in notes], [62, 64])
        self.assertEqual(notes[0].start, 0)
        self.assertEqual(notes[1].start - notes[0].end, 120)
        _, _, _, origin = load_score(midi, 0, max_notes=2, start_note=1, return_origin=True)
        self.assertEqual(origin, 480)
        with self.assertRaisesRegex(ValueError, "Start note"):
            load_score(midi, 0, start_note=3)
        with self.assertRaisesRegex(ValueError, "only 2 remain"):
            load_score(midi, 0, max_notes=3, start_note=1)


if __name__ == "__main__":
    unittest.main()
