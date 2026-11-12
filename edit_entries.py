import os
import shlex
import subprocess
import tempfile
from pathlib import Path
import re 

from ocr_entries import OUTPUT_FILE, extract_entries, load_entries, save_entries


def edit_in_editor(text):
    """Open text in your editor, return the edited result."""
    editor = os.environ.get("EDITOR") or ("notepad" if os.name == "nt" else "nano")

    with tempfile.NamedTemporaryFile(
        "w", suffix=".txt", delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(text)
        path = tmp.name

    try:
        subprocess.run(shlex.split(editor) + [path], check=True)
        return Path(path).read_text(encoding="utf-8").strip()
    finally:
        os.remove(path)


def show_entry(i, entries, confirmed):
    status = "✓ confirmed" if confirmed[i] else "pending"
    done = sum(confirmed)
    print("\n" + "=" * 60)
    print(f"Entry {i + 1} of {len(entries)}  [{status}]   "
          f"Progress: {done}/{len(entries)} confirmed")
    print("=" * 60)
    print(entries[i])
    print("=" * 60)


def split_entry(entry):
    """Ask where to split. Returns a list of 2+ parts, or None if cancelled."""
    lines = entry.splitlines()
    if len(lines) < 2:
        print("  Entry is too short to split.")
        return None

    print()
    for n, line in enumerate(lines, start=1):
        print(f"{n:>3} | {line}")

    ans = input(
        "\nStart a NEW entry at which line number(s)? "
        "e.g. 4 or 4, 9, 13 (blank to cancel) > "
    ).strip()
    if not ans:
        return None

    # accept commas and/or spaces between numbers
    tokens = [t for t in re.split(r"[,\s]+", ans) if t]
    if not all(t.isdigit() for t in tokens):
        print("  Enter line numbers only, separated by commas or spaces.")
        return None

    cuts = sorted({int(t) for t in tokens})
    if cuts[0] < 2 or cuts[-1] > len(lines):
        print(f"  Every number must be between 2 and {len(lines)}.")
        return None

    # boundaries: [0, cut1-1, cut2-1, ..., len(lines)]
    bounds = [0] + [c - 1 for c in cuts] + [len(lines)]
    parts = ["\n".join(lines[a:b]).strip() for a, b in zip(bounds, bounds[1:])]
    parts = [p for p in parts if p]          # drop any empty pieces

    if len(parts) < 2:
        print("  That wouldn't produce more than one entry.")
        return None

    for n, p in enumerate(parts, start=1):
        print(f"\n--- Part {n} of {len(parts)} ---")
        print(p)
    if input(f"\nApply this split into {len(parts)} entries? (y/n) > ").strip().lower() != "y":
        print("  Split cancelled.")
        return None
    return parts


def next_pending(confirmed, start=0):
    """Index of the first unconfirmed entry at or after start, else None."""
    for j in range(start, len(confirmed)):
        if not confirmed[j]:
            return j
    return None


def review(entries):
    confirmed = [False] * len(entries)
    i = 0

    while entries:
        # Past the end: jump back to anything still pending, or finish
        if i >= len(entries):
            pending = next_pending(confirmed)
            if pending is None:
                print("\n🎉 All entries reviewed.")
                break
            print(f"\nReached the end. {confirmed.count(False)} entries still pending.")
            i = pending

        show_entry(i, entries, confirmed)
        cmd = input(
            "[c]onfirm  [e]dit  [s]plit  [d]elete  [b]ack  [n]ext (skip)  [q]uit > "
        ).strip().lower()

        if cmd == "c":
            confirmed[i] = True
            print("  ✓ Confirmed")
            i += 1

        elif cmd == "e":
            print("  ✏ Opening editor...")
            new_text = edit_in_editor(entries[i])
            if not new_text:
                print("  Edited text was empty, keeping the original. Use [d] to delete.")
            else:
                entries[i] = new_text
                confirmed[i] = False   # re-show it so you can check your edit
                save_entries(entries)

        elif cmd == "s":
            parts = split_entry(entries[i])
            if parts:
                entries[i : i + 1] = parts
                confirmed[i : i + 1] = [False] * len(parts)
                save_entries(entries)
                print(f"  ✂ Split into {len(parts)} entries. Reviewing the first one now.")

        elif cmd == "d":
            if input("  Delete this entry? (y/n) > ").strip().lower() == "y":
                entries.pop(i)
                confirmed.pop(i)
                save_entries(entries)
                print(f"  🗑 Deleted ({len(entries)} left)")
                # i now points at the next entry automatically

        elif cmd == "b":
            i = max(0, i - 1)

        elif cmd == "n":
            i += 1

        elif cmd in ("q", "quit"):
            break

        else:
            print("  Didn't understand that.")

    if not entries:
        print("\nNo entries left.")
    return entries, confirmed


def main():
    if OUTPUT_FILE.exists():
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