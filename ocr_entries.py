import pymupdf as fitz
import pytesseract
from pathlib import Path
from PIL import Image
import io
import re
import time

PDF_PATH = "assets/test_week2.pdf"
OUTPUT_FILE = Path("assets/output.txt")
SEPARATOR = "\n" + "-" * 40 + "\n"

TEMPLATE_TITLES = {"title/course code", "equipment/name/use","e¢ Number of people/attendees:"}


def normalize(s):
    return re.sub(r"\s+", " ", s).strip().lower()


# A new entry starts at a marker (@, or a lone e/i) on a line that holds the
# header: instructor, class and time all on that one line
DAY = r"(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?"   # Mon, Tues, Thursday, ...
TIME = r"\d{1,2}\s*[:;.]\s*\d{2}"                    # 11:00, 2;00, 9.15 (OCR-tolerant)

ENTRY_START = re.compile(
    r"(?m)^(?:@\s*|[ei]\s+DSL Team Mtg\s)"
    r"(?="
    r"(?:[^\n]*\n)?"                       # optionally skip to the next line
    r"[^\n]*(?:"
    r"\|"                                  # a pipe
    r"|(?i:REAL\s*TIME)"                   # or the words REAL TIME
    rf"|(?i:\b{DAY}\b)[^\n]*{TIME}"        # or a day name followed by a time
    r")"
    r")"
)


def is_template(entry):
    # the header may span two lines now (name line, then day/date/time line)
    header = " ".join(entry.splitlines()[:2])
    return (
        any(t in normalize(header) for t in TEMPLATE_TITLES)
        or re.search(r"x{2}\s*[:;.]?\s*x{2}", header, re.I) is not None
    )


def is_template(entry):
    header = entry.splitlines()[0]          # instructor | class | time, all one line
    return (
        any(t in normalize(header) for t in TEMPLATE_TITLES)
        or re.search(r"x{2}\s*[:;.]?\s*x{2}", header, re.I) is not None
    )


def is_template(entry):
    header = entry.splitlines()[0]
    title, _, time_part = header.partition("|")
    return (
        normalize(title) in TEMPLATE_TITLES
        or re.search(r"x{2}\s*[:;.]?\s*x{2}", time_part, re.I) is not None
    )


def save_entries(entries, path=OUTPUT_FILE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(e)
            f.write(SEPARATOR)
    print(f"  💾 Saved {len(entries)} entries to {path}")


def load_entries(path=OUTPUT_FILE):
    print(f"  📂 Loading {path}...")
    text = Path(path).read_text(encoding="utf-8")
    entries = [e.strip() for e in text.split(SEPARATOR) if e.strip()]
    print(f"  ✔ Loaded {len(entries)} entries")
    return entries


def extract_entries(pdf_path=PDF_PATH):
    start = time.time()

    print(f"[1/4] Opening {pdf_path}...")
    pages_text = []
    with fitz.open(pdf_path) as doc:
        total = len(doc)
        print(f"      Found {total} pages")

        print("[2/4] Running OCR (this is the slow part)...")
        for n, page in enumerate(doc, start=1):
            t0 = time.time()
            pix = page.get_pixmap(dpi=300)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            pages_text.append(pytesseract.image_to_string(img))
            print(f"      Page {n}/{total} done ({time.time() - t0:.1f}s)", flush=True)

    print("[3/4] Splitting text into entries...")
    text = "\n".join(pages_text)
    raw = split_entries(text)
    print(f"      Found {len(raw)} entries")
    print("[4/4] Removing template entries...")
    entries = [e for e in raw if not is_template(e)]
    print(f"      Dropped {len(raw) - len(entries)} templates, kept {len(entries)}")

    print(f"✔ OCR finished in {time.time() - start:.1f}s\n")
    return entries

if __name__ == "__main__":
    entries = extract_entries()
    for i, e in enumerate(entries):
        print(f"Entry {i}:\n{e}\n" + "-" * 40)
    save_entries(entries)
    print(f"\nKept {len(entries)} real entries.")