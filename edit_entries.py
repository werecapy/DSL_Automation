import os
import shlex
import subprocess
import tempfile
from pathlib import Path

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
    """Ask where to split. Returns (first, second) or None if cancelled."""
    lines = entry.splitlines()
    if len(lines) < 2:
        print("  Entry is too short to split.")
        return None

    print()
    for n, line in enumerate(lines, start=1):
        print(f"{n:>3} | {line}")

    ans = input("\nStart the NEW entry at which line number? (blank to cancel) > ").strip()
    if not ans:
        return None
    if not ans.isdigit() or not 2 <= int(ans) <= len(lines):
        print(f"  Enter a number between 2 and {len(lines)}.")
        return None

    k = int(ans)
    first = "\n".join(lines[: k - 1]).strip()
    second = "\n".join(lines[k - 1 :]).strip()

    print("\n--- First entry ---")
    print(first)
    print("\n--- Second entry ---")
    print(second)
    if input("\nApply this split? (y/n) > ").strip().lower() != "y":
        print("  Split cancelled.")
        return None
    return first, second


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
            result = split_entry(entries[i])
            if result:
                first, second = result
                entries[i : i + 1] = [first, second]
                confirmed[i : i + 1] = [False, False]
                save_entries(entries)
                print("  ✂ Split into two entries. Reviewing the first one now.")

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