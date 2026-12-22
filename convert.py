"""Run the upstream Seed-VC v1 singing inference in an isolated output directory."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "vendor" / "seed-vc"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guide", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--semitones", type=int, default=0)
    parser.add_argument("--cfg", type=float, default=0.7, help="Reference guidance strength (0 to 1)")
    parser.add_argument("--seed", type=int, help="Optional random seed for comparison runs")
    parser.add_argument("--checkpoint", type=Path, help="Optional Seed-VC singing checkpoint")
    parser.add_argument("--config", type=Path, help="Matching Seed-VC config")
    args = parser.parse_args()
    for path in (args.guide, args.reference):
        if not path.is_file():
            parser.error(f"Input file not found: {path}")
    if args.steps < 1:
        parser.error("--steps must be positive")
    if args.seed is not None and not 0 <= args.seed < 2**32:
        parser.error("--seed must be between 0 and 4294967295")
    if not 0 <= args.cfg <= 1:
        parser.error("--cfg must be between 0 and 1")
    if bool(args.checkpoint) != bool(args.config):
        parser.error("--checkpoint and --config must be supplied together")
    for path in (args.checkpoint, args.config):
        if path is not None and not path.is_file():
            parser.error(f"Model file not found: {path}")
    if not (BACKEND / "inference.py").is_file():
        parser.error("Seed-VC is missing; follow the setup instructions in README.md")
    output = args.output.resolve()
    if output in (args.guide.resolve(), args.reference.resolve()):
        parser.error("Output must differ from both inputs")
    if output.exists():
        parser.error(f"Output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["HF_HOME"] = str(ROOT / "models" / "huggingface")
    env["TORCH_HOME"] = str(ROOT / "models" / "torch")
    with tempfile.TemporaryDirectory(prefix="echobard-", dir=output.parent) as temp:
        entry = ["inference.py"] if args.seed is None else [str(ROOT / "seeded_inference.py"), str(args.seed), "inference.py"]
        cmd = [sys.executable, *entry, "--source", str(args.guide.resolve()),
               "--target", str(args.reference.resolve()), "--output", temp,
               "--diffusion-steps", str(args.steps), "--length-adjust", "1.0",
               "--inference-cfg-rate", str(args.cfg),
               "--f0-condition", "True", "--auto-f0-adjust", "False",
               "--semi-tone-shift", str(args.semitones), "--fp16", "True"]
        if args.checkpoint:
            cmd += ["--checkpoint", str(args.checkpoint.resolve()), "--config", str(args.config.resolve())]
        subprocess.run(cmd, cwd=BACKEND, env=env, check=True)
        results = list(Path(temp).glob("*.wav"))
        if len(results) != 1:
            raise RuntimeError(f"Expected one output WAV, found {len(results)} in {temp}")
        shutil.move(str(results[0]), str(output))
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
