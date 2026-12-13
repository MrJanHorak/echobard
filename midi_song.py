"""Experimental: render aligned MIDI with OpenUtau, then convert the guide voice."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import yaml
from midi_score import aligned_notes, build_ustx, load_score

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--midi", type=Path, required=True)
    parser.add_argument("--lyrics", type=Path, required=True, help="Text with one syllable per selected note")
    parser.add_argument("--track", type=int, required=True, help="Zero-based MIDI track index")
    parser.add_argument("--notes", type=int, required=True, help="Number of notes for this short test")
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--singer", required=True, help="Installed OpenUtau singer ID")
    parser.add_argument("--phonemizer", required=True, help="OpenUtau English phonemizer class name")
    parser.add_argument("--renderer", type=Path, default=ROOT / "vendor/openutau-mcp/bin/ou-render.exe")
    parser.add_argument("--guide-output", type=Path, help="Optional new WAV path for the synthesized guide")
    parser.add_argument("--steps", type=int, default=30)
    args = parser.parse_args()
    for path in (args.midi, args.lyrics, args.reference, args.renderer):
        if not path.is_file():
            parser.error(f"File not found: {path}")
    output = args.output.resolve()
    if output.suffix.lower() != ".wav" or output.exists():
        parser.error("Choose a new output filename ending in .wav.")
    if output in (args.midi.resolve(), args.lyrics.resolve(), args.reference.resolve()):
        parser.error("Output must differ from inputs.")
    if args.guide_output:
        guide_output = args.guide_output.resolve()
        if (guide_output.suffix.lower() != ".wav" or guide_output.exists()
                or guide_output == output or guide_output in (args.midi.resolve(), args.lyrics.resolve(), args.reference.resolve())):
            parser.error("Choose a separate new .wav path for the guide output.")
    try:
        bpm, ticks, notes = load_score(args.midi, args.track, args.notes)
        lyrics = args.lyrics.read_text(encoding="utf-8-sig")
        aligned = aligned_notes(notes, ticks, lyrics)
        if notes[-1].end / ticks * 60 / bpm > 30:
            raise ValueError("Start with a segment of 30 seconds or less.")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.steps < 1:
        parser.error("Steps must be positive.")
    # Check in a short-lived child so it does not reserve GPU memory while the
    # separate OpenUtau renderer runs. Never silently substitute CPU conversion.
    cuda = subprocess.run([sys.executable, "-c", "import torch; raise SystemExit(0 if torch.cuda.is_available() else 1)"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if cuda.returncode:
        parser.error("CUDA PyTorch is unavailable in this environment; start from the CUDA-enabled launcher.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="midi-song-", dir=output.parent) as tmp:
        tmp = Path(tmp)
        ustx = tmp / "guide.ustx"
        ustx.write_text(yaml.safe_dump(build_ustx(bpm, aligned, args.singer, args.phonemizer),
                                       allow_unicode=True, sort_keys=False), encoding="utf-8-sig")
        guide_base = tmp / "guide.wav"
        print("Rendering guide vocal with OpenUtau...", flush=True)
        render_env = os.environ.copy()
        dotnet = ROOT / "vendor/dotnet10"
        if (dotnet / "dotnet.exe").is_file():
            render_env["DOTNET_ROOT"] = str(dotnet)
        subprocess.run([str(args.renderer.resolve()), str(ustx), str(guide_base)], check=True, env=render_env)
        guides = list(tmp.glob("guide_*.wav"))
        if len(guides) != 1:
            raise RuntimeError(f"Expected one guide WAV, found {len(guides)}")
        if args.guide_output:
            guide_output.parent.mkdir(parents=True, exist_ok=True)
            with guides[0].open("rb") as source, guide_output.open("xb") as destination:
                shutil.copyfileobj(source, destination)
            print(f"Guide saved to {guide_output}", flush=True)
        cmd = [sys.executable, str(ROOT / "convert.py"), "--guide", str(guides[0]),
               "--reference", str(args.reference.resolve()), "--output", str(output), "--steps", str(args.steps)]
        checkpoint, config = ROOT / "models/manual/singing.pth", ROOT / "models/manual/singing.yml"
        if checkpoint.is_file() and config.is_file():
            cmd += ["--checkpoint", str(checkpoint), "--config", str(config)]
        print("Converting guide to the reference voice...", flush=True)
        subprocess.run(cmd, check=True, env=os.environ.copy())
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
