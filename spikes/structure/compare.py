# pyright: reportMissingImports=false
# (spike libraries are not project dependencies)
"""Throwaway spike: compare two ways of detecting structure in AVB PDFs.

A = pdfplumber + generic layout rules, B = Docling.
Run: uv run --with pdfplumber --with docling python spikes/structure/compare.py
"""

import re
import statistics
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = Path(__file__).parent / "output"
PDFS = ["hausrat_haftpflichtkasse", "phv_vhv", "phv_vpv"]

ZONE = 0.08  # top/bottom share of page height treated as header/footer zone
REPEAT_SHARE = 0.3  # a header/footer line repeats on >= 30% of pages
MAX_HEADING_CHARS = 100

# numbering prefixes: "§3", "§ 3", "A1-6.2", "A 1.2", "1", "1.2.3"
NUMBERING = re.compile(
    r"^(§\s?\d+[a-z]?|[A-Z]\s?\d+(?:[-.]\d+)*(?:\.\d+)*|\d+(?:\.\d+)*\.?)(?=\s|$)"
)


@dataclass
class Heading:
    page: int
    numbering: str
    title: str
    offset: int = 0  # char offset into the full text, set when text is assembled


@dataclass
class Result:
    approach: str
    pdf: str
    runtime: float
    headings: list[Heading]
    text: str  # full cleaned text
    removed_lines: int = 0
    notes: list[str] = field(default_factory=list)


def split_numbering(line: str) -> tuple[str, str]:
    m = NUMBERING.match(line)
    if not m:
        return "", line.strip()
    return m.group(1).strip(), line[m.end() :].strip()


def norm(text: str) -> str:
    """Normalise digits so 'Seite 3' and 'Seite 4' compare equal."""
    return re.sub(r"\d+", "#", re.sub(r"\s+", " ", text.strip()))


# ---------------------------------------------------------------- Approach A


def page_lines(page) -> tuple[list[dict], bool]:
    """Return lines in reading order and whether the page is two-column."""
    words = page.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False)
    two_col = False
    split_x = None
    if len(words) > 50:
        # vertical gap in the x-distribution: a strip around the middle that no word crosses
        mid_lo, mid_hi = page.width * 0.35, page.width * 0.65
        step = 2
        best = None
        x = mid_lo
        while x < mid_hi:
            if not any(w["x0"] < x + step and w["x1"] > x for w in words):
                best = best or [x, x]
                best[1] = x + step
            else:
                if best and (best[1] - best[0]) >= 4:
                    split_x = (best[0] + best[1]) / 2
                    break
                best = None
            x += step
        if split_x is None and best and (best[1] - best[0]) >= 4:
            split_x = (best[0] + best[1]) / 2
        # a real gutter needs text on both sides across most of the page height
        if split_x is not None:
            left = [w for w in words if w["x1"] <= split_x]
            right = [w for w in words if w["x0"] >= split_x]
            two_col = len(left) > 0.25 * len(words) and len(right) > 0.25 * len(words)
    regions = [(0, split_x), (split_x, page.width)] if two_col else [(0, page.width)]
    lines: list[dict] = []
    for x0, x1 in regions:
        crop = page.crop((x0, 0, x1, page.height))
        for ln in crop.extract_text_lines(return_chars=True):
            if not ln["text"].strip():
                continue
            chars = [c for c in ln["chars"] if c["text"].strip()]
            if not chars:
                continue
            bold = sum(
                c["fontname"].lower().count("bold") > 0
                or "bd" in c["fontname"].lower().split("-")[-1][:2]
                for c in chars
            ) / len(chars)
            size = statistics.median(c["size"] for c in chars)
            lines.append(
                {
                    "text": re.sub(r"\s+", " ", ln["text"]).strip(),
                    "top": ln["top"],
                    "bottom": ln["bottom"],
                    "bold": bold,
                    "size": size,
                }
            )
    return lines, two_col


def approach_a(pdf_path: Path) -> Result:
    t0 = time.perf_counter()
    pages: list[list[dict]] = []
    two_col_pages = 0
    with pdfplumber.open(pdf_path) as pdf:
        height = pdf.pages[0].height
        for page in pdf.pages:
            lines, two = page_lines(page)
            two_col_pages += two
            pages.append(lines)

    # header/footer: lines in top/bottom zone whose normalised text repeats on many pages
    zone_count: Counter[str] = Counter()
    for lines in pages:
        seen = set()
        for ln in lines:
            if ln["bottom"] < height * ZONE or ln["top"] > height * (1 - ZONE):
                seen.add(norm(ln["text"]))
        zone_count.update(seen)
    repeating = {
        k for k, v in zone_count.items() if v >= max(3, REPEAT_SHARE * len(pages))
    }

    removed = 0
    kept: list[list[dict]] = []
    for lines in pages:
        keep = []
        for ln in lines:
            in_zone = ln["bottom"] < height * ZONE or ln["top"] > height * (1 - ZONE)
            if in_zone and norm(ln["text"]) in repeating:
                removed += 1
            else:
                keep.append(ln)
        kept.append(keep)

    # body font size = most common size, weighted by characters
    size_chars: Counter[float] = Counter()
    for lines in kept:
        for ln in lines:
            size_chars[round(ln["size"], 1)] += len(ln["text"])
    body = size_chars.most_common(1)[0][0]

    headings: list[Heading] = []
    parts: list[str] = []
    pos = 0
    for pno, lines in enumerate(kept, start=1):
        for ln in lines:
            text = ln["text"]
            is_head = (
                (ln["bold"] >= 0.6 or ln["size"] > body + 0.4)
                and len(text) <= MAX_HEADING_CHARS
                and not text.endswith(".")
                and len(text) > 2
            )
            # a bare number/punctuation line is not a heading
            if is_head and not re.search(r"[A-Za-zÄÖÜäöü]{3}", text):
                is_head = False
            if is_head:
                num, title = split_numbering(text)
                headings.append(Heading(pno, num, title, offset=pos))
            parts.append(text)
            pos += len(text) + 1
    text = "\n".join(parts)
    res = Result(
        "A pdfplumber", pdf_path.stem, time.perf_counter() - t0, headings, text, removed
    )
    res.notes.append(
        f"body font {body}pt, {two_col_pages}/{len(pages)} pages two-column, {len(repeating)} repeating header/footer patterns"
    )
    return res


# ---------------------------------------------------------------- Approach B


def approach_b(pdf_path: Path, converter) -> Result:
    from docling_core.types.doc.items.text import SectionHeaderItem, TextItem  # noqa: F401

    t0 = time.perf_counter()
    doc = converter.convert(str(pdf_path)).document
    headings: list[Heading] = []
    parts: list[str] = []
    pos = 0
    for item, _level in doc.iterate_items():
        label = getattr(item, "label", None)
        text = getattr(item, "text", None)
        if not text:
            continue
        label = str(getattr(label, "value", label))
        if label in ("page_header", "page_footer"):
            continue  # Docling already moves these to the furniture layer; not counted as removed
        page = item.prov[0].page_no if getattr(item, "prov", None) else 0
        if label == "section_header":
            num, title = split_numbering(text.strip())
            headings.append(Heading(page, num, title, offset=pos))
        parts.append(text.strip())
        pos += len(text.strip()) + 1
    full = "\n".join(parts)
    removed = 0
    res = Result(
        "B docling", pdf_path.stem, time.perf_counter() - t0, headings, full, removed
    )
    res.notes.append(
        "header/footer: Docling drops them itself; count not exposed -> 0 (not comparable)"
    )
    return res


# ---------------------------------------------------------------- reporting


def sections(res: Result) -> list[tuple[Heading | None, str]]:
    """Split the text at every heading; section 0 is the preamble before the first one."""
    hs = res.headings
    out: list[tuple[Heading | None, str]] = []
    bounds = [h.offset for h in hs] + [len(res.text)]
    out.append((None, res.text[: bounds[0]] if hs else res.text))
    for i, h in enumerate(hs):
        out.append((h, res.text[bounds[i] : bounds[i + 1]]))
    return out


def stats(res: Result) -> dict:
    secs = sections(res)
    total = max(len(res.text), 1)
    under = sum(len(t) for h, t in secs if h is not None)
    sizes = [len(t) for h, t in secs if h is not None]
    return {
        "runtime": res.runtime,
        "headings": len(res.headings),
        "under": under / total,
        "min": min(sizes) if sizes else 0,
        "median": int(statistics.median(sizes)) if sizes else 0,
        "max": max(sizes) if sizes else 0,
        "removed": res.removed_lines,
    }


def write_markdown(res: Result) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"{res.pdf}__{res.approach.split()[1]}.md"
    lines = [f"# {res.pdf} - {res.approach}", ""]
    lines += [f"_{n}_" for n in res.notes] + [""]
    pages = {}
    for h in res.headings:
        pages[id(h)] = h.page
    for h, body in sections(res):
        if h is None:
            lines += ["## (before first heading)", ""]
            body_text = body
        else:
            lines += [f"## [p.{h.page}] `{h.numbering or '-'}` {h.title}", ""]
            # drop the heading line itself from the body
            body_text = body.split("\n", 1)[1] if "\n" in body else ""
        lines += [body_text.strip(), ""]
    (OUT / name).write_text("\n".join(lines), encoding="utf-8")


def sanity(results: list[Result]) -> None:
    print("\nSanity check hausrat_haftpflichtkasse.pdf")
    for res in results:
        if res.pdf != "hausrat_haftpflichtkasse":
            continue

        def find(pat: str, page: int, res: Result = res):
            return [
                h
                for h in res.headings
                if re.search(pat, h.title + " " + h.numbering) and h.page == page
            ]

        def find_any(pat: str, res: Result = res):
            return [
                (h.page, h.numbering, h.title)
                for h in res.headings
                if re.search(pat, f"{h.numbering} {h.title}")
            ][:5]

        a = find(r"Versicherte Gefahren", 15)
        b = find(r"Anzuwendendes Recht", 26)
        wrong = [h for h in res.headings if "begrenzt." in h.title and h.page == 19]
        print(f"  [{res.approach}]")
        print(
            f"    '§1 Versicherte Gefahren' on p.15: {'FOUND' if a else 'missing'}  (all hits: {find_any('Versicherte Gefahren')})"
        )
        print(
            f"    '§40 Anzuwendendes Recht' on p.26: {'FOUND' if b else 'missing'}  (all hits: {find_any('Anzuwendendes Recht')})"
        )
        print(
            f"    '§ 9 Nr. 2 b)) begrenzt.' p.19 wrongly a heading: {'YES (false positive)' if wrong else 'no'}"
        )


def main() -> None:
    t = time.perf_counter()
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(do_ocr=False)
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )
    print(f"Docling converter init (OCR off): {time.perf_counter() - t:.1f}s")

    results: list[Result] = []
    for name in PDFS:
        path = DATA / f"{name}.pdf"
        for fn in (lambda p: approach_a(p), lambda p: approach_b(p, converter)):
            res = fn(path)
            write_markdown(res)
            results.append(res)
            print(f"done {res.pdf} {res.approach}: {res.runtime:.1f}s")

    print()
    hdr = f"{'pdf':26} {'approach':13} {'time s':>7} {'heads':>6} {'under%':>7} {'min':>5} {'med':>5} {'max':>6} {'hdr/ftr removed':>16}"
    print(hdr)
    print("-" * len(hdr))
    for r in results:
        s = stats(r)
        print(
            f"{r.pdf:26} {r.approach:13} {s['runtime']:7.1f} {s['headings']:6d} {s['under'] * 100:6.1f}% {s['min']:5d} {s['median']:5d} {s['max']:6d} {s['removed']:16d}"
        )

    sanity(results)

    print("\nExample headings (every n-th, evenly spread)")
    for r in results:
        print(f"\n{r.pdf} / {r.approach}")
        for n in r.notes:
            print(f"  note: {n}")
        hs = r.headings
        step = max(len(hs) // 10, 1)
        for h in hs[::step][:10]:
            print(f"  p.{h.page:<3} {h.numbering or '-':8} {h.title[:70]}")


if __name__ == "__main__":
    main()
