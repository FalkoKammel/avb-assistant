from dataclasses import dataclass
from pathlib import Path


@dataclass
class Chunk:
    text: str
    page: int = 1
    clause: str | None = None

    def preview(self, n: int = 60) -> str:
        text = self.text.replace("\n", " ")
        return text[:n] + "..." if len(text) > n else text


def read_paragraphs(path: str | Path) -> list[str]:
    with open(path, encoding="utf-8") as f:
        text = f.read()

    paragraphs = []
    current = []

    for line in text.splitlines():
        if line.strip():
            current.append(line.strip())
        else:
            if current:
                paragraphs.append("\n".join(current))
            current = []
    if current:
        paragraphs.append("\n".join(current))
    return paragraphs


def make_chunks(paragraphs: list[str]) -> list[Chunk]:
    chunks = []
    last_clause = None

    for paragraph in paragraphs:
        if paragraph.startswith("§"):
            last_clause = paragraph.splitlines()[0]
        chunks.append(Chunk(text=paragraph, clause=last_clause))

    return chunks


def chunk_by_clause(paragraphs: list[str], max_chars: int = 1000) -> list[Chunk]:
    chunks = []
    current = []
    last_clause = None
    for paragraph in paragraphs:
        if paragraph.startswith("§"):
            if current:
                chunks.append(Chunk(text="\n\n".join(current), clause=last_clause))
            current = []
            current.append(paragraph)
            last_clause = paragraph.splitlines()[0]
        elif len("\n\n".join(current + [paragraph])) > max_chars:
            if current:
                chunks.append(Chunk(text="\n\n".join(current), clause=last_clause))
            current = []
            current.append(paragraph)
        else:
            current.append(paragraph)
    if current:
        chunks.append(Chunk(text="\n\n".join(current), clause=last_clause))
    return chunks


if __name__ == "__main__":
    try:
        paragraphs = read_paragraphs("avb_beispiel.txt")
        chunks = make_chunks(paragraphs)
        for paragraph in paragraphs:
            print(paragraph)

        if not chunks:
            print("Keine Absätze gefunden")
        else:
            for index, chunk in enumerate(chunks, start=1):
                print(f"{index}: [{chunk.clause or '-'}] {chunk.preview()}")
    except FileNotFoundError as e:
        print(f"Datei nicht gefunden: {e.filename}")
