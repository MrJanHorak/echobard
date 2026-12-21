import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from assemble_song import assemble_sections
from song_project import load_project, save_project, validate_section_ranges


class SongProjectTests(unittest.TestCase):
    def test_save_and_join_sections_at_midi_times(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rate = 8000
            clips = []
            for name, level in (("first.wav", 0.2), ("second.wav", 0.3)):
                audio = np.zeros(int(rate * 1.2), dtype="float32")
                audio[rate:rate + 800] = level
                path = root / name
                sf.write(path, audio, rate)
                clips.append(path)
            sections = [{"voice_wav": str(clips[0]), "start_seconds": 2.0, "lead_in_seconds": 1.0},
                        {"voice_wav": str(clips[1]), "start_seconds": 4.0, "lead_in_seconds": 1.0}]
            project_path = root / "song.echobard.json"
            settings = {"midi": "test.mid", "reference": "me.wav", "guide_output": "guide.wav",
                        "output": "voice.wav", "track": 0, "start_note": 0, "notes": 3,
                        "lyrics": "la + la", "device": "CPU (tested)", "steps": 30,
                        "cfg": 0.7, "pitch": 0}
            save_project(project_path, settings, sections)
            loaded = load_project(project_path)
            self.assertEqual(loaded["settings"]["lyrics"], "la + la")
            output = root / "song.wav"
            duration = assemble_sections(loaded["sections"], output)
            audio, saved_rate = sf.read(output)
            self.assertEqual(saved_rate, rate)
            self.assertAlmostEqual(duration, 4.2, places=2)
            self.assertLess(abs(audio[rate]), 0.01)
            self.assertAlmostEqual(audio[2 * rate], 0.2, places=2)
            self.assertAlmostEqual(audio[4 * rate], 0.3, places=2)
            with self.assertRaisesRegex(ValueError, "new output"):
                assemble_sections(loaded["sections"], output)

    def test_rejects_overlapping_note_ranges(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            validate_section_ranges([{"start_note": 0, "note_count": 8},
                                     {"start_note": 7, "note_count": 8}])


if __name__ == "__main__":
    unittest.main()
