from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


@dataclass
class Page:
    text: str
    number: int


def extract_pages(path: str | Path) -> list[Page]:
    pages: list[Page] = []
    reader = PdfReader(path)
    for index, page in enumerate(reader.pages, start=1):
        pages.append(Page(text=page.extract_text(), number=index))
    return pages
