"""Experimental: render aligned MIDI with OpenUtau, then convert the guide voice."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import yaml
from midi_score import aligned_notes, build_ustx, load_score

ROOT = Path(__file__).resolve().parent


def remove_vibrato_after_tuning(original_doc, tuned_doc, strength=1.0):
    """Keep the selected score intact while retaining tuned pitch curves."""
    original_parts = original_doc["voice_parts"]
    tuned_parts = tuned_doc["voice_parts"]
    if ([p.get("position", 0) for p in original_parts] != [p.get("position", 0) for p in tuned_parts]
            or original_doc["bpm"] != tuned_doc["bpm"]):
        raise ValueError("Pitch shaping unexpectedly changed the score timing.")
    original_notes = [n for p in original_parts for n in p["notes"]]
    tuned_notes = [n for p in tuned_parts for n in p["notes"]]
    def key(note):
        return note["position"], note["duration"], note["tone"], note["lyric"]
    if [key(n) for n in original_notes] != [key(n) for n in tuned_notes]:
        raise ValueError("Pitch shaping unexpectedly changed the notes or lyrics.")
    for note in tuned_notes:
        note["vibrato"]["length"] = 0
        points = note.get("pitch", {}).get("data", [])
        # Preserve the starting pitch of transitions from a previous note.
        # Scale deviations relative to a straight approach to the target pitch.
        if points:
            first_x, first_y = points[0]["x"], points[0]["y"]
            for point in points:
                x = point["x"]
                baseline = first_y * min(1.0, max(0.0, x / first_x)) if first_x < 0 and x < 0 else 0.0
                point["y"] = baseline + strength * (point["y"] - baseline)
    for part in tuned_parts:
        for curve in part.get("curves", []):
            if curve.get("abbr", "").lower() == "pitd":
                curve["ys"] = [round(y * strength) for y in curve.get("ys", [])]
    return tuned_doc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--midi", type=Path, required=True)
    parser.add_argument("--lyrics", type=Path, required=True, help="Text with one syllable per selected note")
    parser.add_argument("--track", type=int, required=True, help="Zero-based MIDI track index")
    parser.add_argument("--start-note", type=int, default=0, help="Zero-based note index within the track")
    parser.add_argument("--notes", type=int, required=True, help="Number of notes for this short test")
    parser.add_argument("--reference", type=Path, help="Voice reference for conversion")
    parser.add_argument("--output", type=Path, help="Converted vocal WAV")
    parser.add_argument("--singer", required=True, help="Installed OpenUtau singer ID")
    parser.add_argument("--phonemizer", required=True, help="OpenUtau English phonemizer class name")
    parser.add_argument("--renderer", type=Path, default=ROOT / "vendor/openutau-mcp/bin/ou-render.exe")
    parser.add_argument("--guide-device", choices=("cpu", "directml"), required=True,
                        help="Guide synthesis device. DirectML is experimental on this GPU.")
    parser.add_argument("--directml-index", type=int, default=1, help="DirectML device ID (RTX 3050 is 1 on this PC)")
    parser.add_argument("--guide-output", type=Path, help="Optional new WAV path for the synthesized guide")
    parser.add_argument("--guide-only", action="store_true", help="Render and save the guide without voice conversion")
    parser.add_argument("--gentle-vibrato", action="store_true", help="Add subtle vibrato to notes at least 0.45 seconds long")
    parser.add_argument("--shape-pitch", action="store_true", help="Shape note transitions without vibrato")
    parser.add_argument("--shape-strength", type=float, default=1.0, choices=(0.5, 1.0, 1.5), help="Pitch shaping strength: 0.5, 1.0 or 1.5")
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--cfg", type=float, default=0.7, help="Seed-VC reference guidance from 0 to 1")
    parser.add_argument("--semitones", type=int, default=0, help="Transpose the converted vocal")
    args = parser.parse_args()
    if args.shape_pitch and args.gentle_vibrato:
        parser.error("Choose pitch shaping or vibrato, not both.")
    for path in (args.midi, args.lyrics, args.renderer):
        if not path.is_file():
            parser.error(f"File not found: {path}")
    if args.guide_only:
        if not args.guide_output:
            parser.error("--guide-only requires --guide-output.")
    else:
        if not args.reference or not args.reference.is_file() or not args.output:
            parser.error("Conversion requires an existing --reference and a new --output WAV.")
    protected_inputs = {args.midi.resolve(), args.lyrics.resolve()}
    if args.reference:
        protected_inputs.add(args.reference.resolve())
    output = args.output.resolve() if args.output else None
    if output:
        if output.suffix.lower() != ".wav" or output.exists():
            parser.error("Choose a new output filename ending in .wav.")
        if output in protected_inputs:
            parser.error("Output must differ from inputs.")
    guide_output = None
    if args.guide_output:
        guide_output = args.guide_output.resolve()
        if (guide_output.suffix.lower() != ".wav" or guide_output.exists()
                or guide_output == output or guide_output in protected_inputs):
            parser.error("Choose a separate new .wav path for the guide output.")
    try:
        bpm, ticks, notes = load_score(args.midi, args.track, args.notes, args.start_note)
        lyrics = args.lyrics.read_text(encoding="utf-8-sig")
        aligned = aligned_notes(notes, ticks, lyrics)
        if notes[-1].end / ticks * 60 / bpm > 30:
            raise ValueError("Selected notes exceed 30 seconds; reduce the note count.")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.steps < 1:
        parser.error("Steps must be positive.")
    if not 0 <= args.cfg <= 1:
        parser.error("Guidance must be between 0 and 1.")
    if not -12 <= args.semitones <= 12:
        parser.error("Pitch shift must be between -12 and 12 semitones.")
    if not args.guide_only:
        # Check in a short-lived child so it does not reserve GPU memory while
        # OpenUtau runs. Never silently substitute CPU conversion.
        cuda = subprocess.run([sys.executable, "-c", "import torch; raise SystemExit(0 if torch.cuda.is_available() else 1)"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if cuda.returncode:
            parser.error("CUDA PyTorch is unavailable in this environment; start from the CUDA-enabled launcher.")
    temp_parent = guide_output.parent if args.guide_only else output.parent
    temp_parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="midi-song-", dir=temp_parent) as tmp:
        tmp = Path(tmp)
        ustx = tmp / "guide.ustx"
        ustx.write_text(yaml.safe_dump(build_ustx(bpm, aligned, args.singer, args.phonemizer,
                                                 gentle_vibrato=args.gentle_vibrato),
                                       allow_unicode=True, sort_keys=False), encoding="utf-8-sig")
        guide_base = tmp / "guide.wav"
        print("Rendering guide vocal with OpenUtau...", flush=True)
        render_env = os.environ.copy()
        dotnet = ROOT / "vendor/dotnet10"
        if (dotnet / "dotnet.exe").is_file():
            render_env["DOTNET_ROOT"] = str(dotnet)
        renderer_dir = args.renderer.resolve().parent
        if (renderer_dir / "installed.txt").exists():
            parser.error("The renderer is not in portable mode; refusing to alter shared OpenUtau preferences.")
        prefs_path = renderer_dir / "prefs.json"
        lock_path = renderer_dir / ".echobard-render.lock"
        try:
            lock_fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            parser.error(f"The renderer is busy or a stale lock exists: {lock_path}")
        original = None
        prefs_read = False
        try:
            original = prefs_path.read_bytes() if prefs_path.exists() else None
            prefs_read = True
            prefs = json.loads(original.decode("utf-8-sig")) if original else {}
            prefs["OnnxRunner"] = "CPU" if args.guide_device == "cpu" else "DirectML"
            prefs["OnnxGpu"] = args.directml_index
            prefs_path.write_text(json.dumps(prefs), encoding="utf-8")
            print(f"Guide renderer requested: {args.guide_device}", flush=True)
            if args.shape_pitch:
                tuned = tmp / "tuned.ustx"
                subprocess.run([str(args.renderer.resolve()), "tune", str(ustx), str(tuned)], check=True, env=render_env)
                original_doc = yaml.safe_load(ustx.read_text(encoding="utf-8-sig"))
                tuned_doc = yaml.safe_load(tuned.read_text(encoding="utf-8-sig"))
                remove_vibrato_after_tuning(original_doc, tuned_doc, args.shape_strength)
                tuned.write_text(yaml.safe_dump(tuned_doc, allow_unicode=True, sort_keys=False), encoding="utf-8-sig")
                ustx = tuned
                print("Shaped pitch; vibrato disabled on all notes.", flush=True)
            subprocess.run([str(args.renderer.resolve()), str(ustx), str(guide_base)], check=True, env=render_env)
        finally:
            if prefs_read:
                if original is None:
                    prefs_path.unlink(missing_ok=True)
                else:
                    prefs_path.write_bytes(original)
            os.close(lock_fd)
            lock_path.unlink(missing_ok=True)
        guides = list(tmp.glob("guide_*.wav"))
        if len(guides) != 1:
            raise RuntimeError(f"Expected one guide WAV, found {len(guides)}")
        if guide_output:
            guide_output.parent.mkdir(parents=True, exist_ok=True)
            with guides[0].open("rb") as source, guide_output.open("xb") as destination:
                shutil.copyfileobj(source, destination)
            print(f"Guide saved to {guide_output}", flush=True)
        if args.guide_only:
            return
        cmd = [sys.executable, str(ROOT / "convert.py"), "--guide", str(guides[0]),
               "--reference", str(args.reference.resolve()), "--output", str(output), "--steps", str(args.steps),
               "--cfg", str(args.cfg), "--semitones", str(args.semitones)]
        checkpoint, config = ROOT / "models/manual/singing.pth", ROOT / "models/manual/singing.yml"
        if checkpoint.is_file() and config.is_file():
            cmd += ["--checkpoint", str(checkpoint), "--config", str(config)]
        print("Converting guide to the reference voice...", flush=True)
        subprocess.run(cmd, check=True, env=os.environ.copy())
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
