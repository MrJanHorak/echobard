"""Prepare a first, reviewable word-to-note lyric draft from a text file."""
import argparse
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--notes", type=int, required=True)
    args = parser.parse_args()
    if args.notes < 1:
        parser.error("--notes must be positive")
    if args.output.exists() or args.output.resolve() == args.input.resolve():
        parser.error("Choose a new output file; the input will not be overwritten")
    text = args.input.read_text(encoding="utf-8-sig")
    text = re.sub(r"(?m)^\s*\[[^\]\r\n]*\]\s*$", "", text)
    words = re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)*", text, flags=re.UNICODE)
    if len(words) < args.notes:
        parser.error(f"Only {len(words)} words found for {args.notes} notes; edit the alignment manually")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(" ".join(words[:args.notes]) + "\n", encoding="utf-8")
    print(f"Saved {args.notes} provisional word-to-note tokens to {args.output}.")
    print("Review and edit: split syllables or use + for an extended syllable. This alignment is only a guess.")


if __name__ == "__main__":
    main()
