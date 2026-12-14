"""Prepare a first, reviewable word-to-note lyric draft from a text file."""
import argparse
from pathlib import Path
import re


def draft_words(text, count):
    text = re.sub(r"(?m)^\s*\[[^\]\r\n]*\]\s*$", "", text)
    words = re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)*", text, flags=re.UNICODE)
    if len(words) < count:
        raise ValueError(f"Only {len(words)} words found for {count} notes; edit the alignment manually")
    return " ".join(words[:count])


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
    try:
        draft = draft_words(text, args.notes)
    except ValueError as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(draft + "\n", encoding="utf-8")
    print(f"Saved {args.notes} provisional word-to-note tokens to {args.output}.")
    print("Review and edit: split syllables or use + for an extended syllable. This alignment is only a guess.")


if __name__ == "__main__":
    main()
