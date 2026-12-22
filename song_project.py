"""Save and reopen private EchoBard song setups."""
import json
import math
import os
from pathlib import Path
import tempfile


FORMAT = "echobard-song"
VERSION = 1


def validate_section_ranges(sections: list[dict]):
    ranges = []
    for section in sections:
        if not isinstance(section, dict):
            raise ValueError("Invalid section in song project.")
        if "start_note" not in section or "note_count" not in section:
            continue
        start, count = section["start_note"], section["note_count"]
        if not isinstance(start, int) or not isinstance(count, int) or start < 0 or count < 1:
            raise ValueError("A converted section has an invalid note range.")
        ranges.append((start, start + count))
    ranges.sort()
    for previous, current in zip(ranges, ranges[1:]):
        if current[0] < previous[1]:
            raise ValueError("Converted sections overlap in MIDI notes. Remove or replace one before exporting.")


def save_project(path: Path, settings: dict, sections: list[dict], rendered_guide: dict | None = None):
    path = Path(path)
    if not path.name.endswith(".echobard.json"):
        raise ValueError("Project filename must end in .echobard.json.")
    if not isinstance(settings, dict) or not isinstance(sections, list):
        raise ValueError("Invalid project data.")
    payload = {"format": FORMAT, "version": VERSION, "settings": settings,
               "sections": sections, "rendered_guide": rendered_guide}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         suffix=".echobard.json.tmp", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def load_project(path: Path):
    path = Path(path)
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict) or payload.get("format") != FORMAT or payload.get("version") != VERSION:
        raise ValueError("This is not a supported EchoBard song project.")
    if not isinstance(payload.get("settings"), dict) or not isinstance(payload.get("sections"), list):
        raise ValueError("The song project is missing its settings or sections.")
    settings = payload["settings"]
    if not isinstance(settings.get("gentle_vibrato", False), bool):
        raise ValueError("The song project has invalid vibrato settings.")
    if not isinstance(settings.get("shape_pitch", False), bool):
        raise ValueError("The song project has invalid pitch shaping settings.")
    if settings.get("shape_strength", 1.0) not in (0.5, 1.0, 1.5):
        raise ValueError("The song project has invalid pitch shaping strength.")
    text_keys = ("midi", "reference", "guide_output", "output", "lyrics", "device")
    integer_keys = ("track", "start_note", "notes", "steps", "pitch")
    if (any(not isinstance(settings.get(key), str) for key in text_keys)
            or any(type(settings.get(key)) is not int for key in integer_keys)
            or not isinstance(settings.get("cfg"), (int, float))
            or not math.isfinite(settings["cfg"])):
        raise ValueError("The song project has invalid settings.")
    for section in payload["sections"]:
        if (not isinstance(section, dict) or not isinstance(section.get("voice_wav"), str)
                or not isinstance(section.get("start_seconds"), (int, float))
                or not isinstance(section.get("lead_in_seconds"), (int, float))
                or not math.isfinite(section["start_seconds"])
                or not math.isfinite(section["lead_in_seconds"])):
            raise ValueError("The song project has an invalid converted section.")
    validate_section_ranges(payload["sections"])
    return payload
