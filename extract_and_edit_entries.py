import argparse
import io
import os
import re
import shlex
import subprocess
import tempfile
import time
from pathlib import Path

import pymupdf as fitz
import pytesseract
from PIL import Image

PDF_PATH = "assets/test_week2.pdf"
OUTPUT_FILE = Path("assets/output.txt")
SEPARATOR = "\n" + "-" * 40 + "\n"
TEMPLATE_TITLES = {"title/course code", "equipment/name/use"}


def normalize(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def split_entries(text):
    parts = re.split(r"(?mi)^(?=.*\|\s*REAL\s*TIME)", text)
    return [part.strip() for part in parts if re.search(r"REAL\s*TIME", part, re.I)]


def is_template(entry):
    header = entry.splitlines()[0]
    title, _, time_part = header.partition("|")
    return (
        normalize(title) in TEMPLATE_TITLES
        or re.search(r"x{2}\s*[:;.]?\s*x{2}", time_part, re.I) is not None
    )


def extract_entries(pdf_path=PDF_PATH):
    started = time.time()
    pages_text = []
    with fitz.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            pixmap = page.get_pixmap(dpi=300)
            image = Image.open(io.BytesIO(pixmap.tobytes("png")))
            pages_text.append(pytesseract.image_to_string(image))
            print(f"Processed page {page_number}/{len(document)}", flush=True)

    text = "\n".join(pages_text)
    entries = [entry for entry in split_entries(text) if not is_template(entry)]
    print(f"OCR finished in {time.time() - started:.1f}s; kept {len(entries)} entries.")
    return entries


def save_entries(entries, path=OUTPUT_FILE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as output:
        for entry in entries:
            output.write(entry)
            output.write(SEPARATOR)
    print(f"Saved {len(entries)} entries to {path}")


def load_entries(path=OUTPUT_FILE):
    print(f"Loading {path}...")
    text = Path(path).read_text(encoding="utf-8")
    entries = [entry.strip() for entry in text.split(SEPARATOR) if entry.strip()]
    print(f"Loaded {len(entries)} entries")
    return entries


def edit_in_editor(text):
    """Open text in the configured editor and return the edited result."""
    editor = os.environ.get("EDITOR") or ("notepad" if os.name == "nt" else "nano")

    with tempfile.NamedTemporaryFile(
        "w", suffix=".txt", delete=False, encoding="utf-8"
    ) as temporary_file:
        temporary_file.write(text)
        path = temporary_file.name

    try:
        subprocess.run(shlex.split(editor) + [path], check=True)
        return Path(path).read_text(encoding="utf-8").strip()
    finally:
        os.remove(path)


def show_entry(index, entries, confirmed):
    status = "✓ confirmed" if confirmed[index] else "pending"
    done = sum(confirmed)
    print("\n" + "=" * 60)
    print(
        f"Entry {index + 1} of {len(entries)}  [{status}]   "
        f"Progress: {done}/{len(entries)} confirmed"
    )
    print("=" * 60)
    print(entries[index])
    print("=" * 60)


def split_entry(entry):
    """Ask where to split. Return 2+ parts, or None if cancelled."""
    lines = entry.splitlines()
    if len(lines) < 2:
        print("  Entry is too short to split.")
        return None

    print()
    for number, line in enumerate(lines, start=1):
        print(f"{number:>3} | {line}")

    answer = input(
        "\nStart a NEW entry at which line number(s)? "
        "e.g. 4 or 4, 9, 13 (blank to cancel) > "
    ).strip()
    if not answer:
        return None

    tokens = [token for token in re.split(r"[,\s]+", answer) if token]
    if not all(token.isdigit() for token in tokens):
        print("  Enter line numbers only, separated by commas or spaces.")
        return None

    cuts = sorted({int(token) for token in tokens})
    if cuts[0] < 2 or cuts[-1] > len(lines):
        print(f"  Every number must be between 2 and {len(lines)}.")
        return None

    bounds = [0] + [cut - 1 for cut in cuts] + [len(lines)]
    parts = ["\n".join(lines[start:end]).strip() for start, end in zip(bounds, bounds[1:])]
    parts = [part for part in parts if part]
    if len(parts) < 2:
        print("  That wouldn't produce more than one entry.")
        return None

    for number, part in enumerate(parts, start=1):
        print(f"\n--- Part {number} of {len(parts)} ---")
        print(part)
    if input(
        f"\nApply this split into {len(parts)} entries? (y/n) > "
    ).strip().lower() != "y":
        print("  Split cancelled.")
        return None
    return parts


def next_pending(confirmed, start=0):
    """Return the first unconfirmed index at or after start, or None."""
    for index in range(start, len(confirmed)):
        if not confirmed[index]:
            return index
    return None


def review(entries):
    confirmed = [False] * len(entries)
    index = 0

    while entries:
        if index >= len(entries):
            pending = next_pending(confirmed)
            if pending is None:
                print("\n🎉 All entries reviewed.")
                break
            print(f"\nReached the end. {confirmed.count(False)} entries still pending.")
            index = pending

        show_entry(index, entries, confirmed)
        command = input(
            "[c]onfirm  [e]dit  [s]plit  [d]elete  [b]ack  [n]ext (skip)  [q]uit > "
        ).strip().lower()

        if command == "c":
            confirmed[index] = True
            print("  ✓ Confirmed")
            index += 1
        elif command == "e":
            print("  ✏ Opening editor...")
            new_text = edit_in_editor(entries[index])
            if not new_text:
                print("  Edited text was empty, keeping the original. Use [d] to delete.")
            else:
                entries[index] = new_text
                confirmed[index] = False
                save_entries(entries)
        elif command == "s":
            parts = split_entry(entries[index])
            if parts:
                entries[index : index + 1] = parts
                confirmed[index : index + 1] = [False] * len(parts)
                save_entries(entries)
                print(f"  ✂ Split into {len(parts)} entries. Reviewing the first one now.")
        elif command == "d":
            if input("  Delete this entry? (y/n) > ").strip().lower() == "y":
                entries.pop(index)
                confirmed.pop(index)
                save_entries(entries)
                print(f"  🗑 Deleted ({len(entries)} left)")
        elif command == "b":
            index = max(0, index - 1)
        elif command == "n":
            index += 1
        elif command in ("q", "quit"):
            break
        else:
            print("  Didn't understand that.")

    if not entries:
        print("\nNo entries left.")
    return entries, confirmed


def print_entries(entries):
    for index, entry in enumerate(entries):
        print(f"Entry {index}:\n{entry}\n" + "-" * 40)


def main():
    parser = argparse.ArgumentParser(
        description="Extract PDF entries and review, edit, or split them."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--extract-only",
        action="store_true",
        help="Extract entries from the PDF, save them, and exit.",
    )
    mode.add_argument(
        "--reextract",
        action="store_true",
        help="Extract entries from the PDF, then review them.",
    )
    args = parser.parse_args()

    if args.extract_only or args.reextract:
        print(f"Extracting entries from {PDF_PATH}...")
        entries = extract_entries()
        save_entries(entries)
        print_entries(entries)
        if args.extract_only:
            return
    elif OUTPUT_FILE.exists():
        entries = load_entries()
    else:
        print("No saved output found, running OCR...")
        entries = extract_entries()
        save_entries(entries)

    entries, confirmed = review(entries)
    save_entries(entries)
    print(f"\nDone. {sum(confirmed)}/{len(entries)} entries confirmed this session.")


if __name__ == "__main__":
    main()
