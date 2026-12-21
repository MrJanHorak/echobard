"""Place converted vocal sections on their original MIDI timeline."""
import argparse
import math
from pathlib import Path

import numpy as np
import soundfile as sf

from song_project import load_project, validate_section_ranges


def assemble_sections(sections: list[dict], output: Path):
    if not sections:
        raise ValueError("Convert at least one MIDI section before exporting a song.")
    validate_section_ranges(sections)
    output = Path(output)
    if output.suffix.lower() != ".wav" or output.exists():
        raise ValueError("Choose a new output filename ending in .wav.")
    clips = []
    sample_rate = channels = None
    for section in sections:
        if not isinstance(section, dict):
            raise ValueError("Invalid section in song project.")
        path = Path(section["voice_wav"])
        start = float(section["start_seconds"])
        lead_in = float(section["lead_in_seconds"])
        if not path.is_file() or not math.isfinite(start) or not math.isfinite(lead_in) or start < 0 or lead_in < 0:
            raise ValueError(f"Invalid or missing converted section: {path}")
        audio, rate = sf.read(path, dtype="float32", always_2d=True)
        if len(audio) == 0:
            raise ValueError(f"Empty converted section: {path}")
        if sample_rate is None:
            sample_rate, channels = rate, audio.shape[1]
        elif rate != sample_rate or audio.shape[1] != channels:
            raise ValueError("All converted sections must have the same sample rate and channel count.")
        position = round((start - lead_in) * rate)
        if position < 0:
            audio = audio[-position:]
            position = 0
        if len(audio):
            clips.append((position, audio))
    if not clips:
        raise ValueError("No section audio remains after trimming its lead-in.")
    end = max(position + len(audio) for position, audio in clips)
    if end > sample_rate * 60 * 20:
        raise ValueError("The assembled timeline exceeds 20 minutes.")
    result = np.zeros((end, channels), dtype="float32")
    for position, audio in clips:
        result[position:position + len(audio)] += audio
    peak = float(np.max(np.abs(result)))
    if peak > 0.99:
        result *= 0.99 / peak
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        sf.write(stream, result, sample_rate, format="WAV", subtype="PCM_24")
    return len(result) / sample_rate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True, help="Saved .echobard.json song project")
    parser.add_argument("--output", type=Path, required=True, help="New WAV filename")
    args = parser.parse_args()
    project = load_project(args.project)
    try:
        duration = assemble_sections(project["sections"], args.output)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Saved {args.output.resolve()} ({duration:.1f} seconds)")


if __name__ == "__main__":
    main()
