import re
from dataclasses import dataclass

from avb.extract import Block
from avb.sources import Source


@dataclass
class Chunk:
    text: str
    page: int = 1
    clause: str | None = None

    def preview(self, n: int = 60) -> str:
        text = self.text.replace("\n", " ")
        return text[:n] + "..." if len(text) > n else text


def make_chunks(blocks: list[Block], clause: str | None, max_chars: int) -> list[Chunk]:
    """Split one section into chunks at block boundaries, each at most max_chars
    (a single longer block becomes its own chunk)."""
    chunks: list[Chunk] = []
    part: list[Block] = []
    part_length = 0
    for block in blocks:
        if part and part_length + len(block.text) > max_chars:
            chunks.append(Chunk("\n".join(b.text for b in part), part[0].page, clause))
            part = []
            part_length = 0
        part.append(block)
        part_length += len(block.text)
    if part:
        chunks.append(Chunk("\n".join(b.text for b in part), part[0].page, clause))
    return chunks


def chunk_blocks(blocks: list[Block], max_chars: int = 1500) -> list[Chunk]:
    result: list[Chunk] = []
    current_clause: str | None = None
    current_blocks: list[Block] = []
    for block in blocks:
        if block.kind == "heading":
            if current_blocks:
                result.extend(make_chunks(current_blocks, current_clause, max_chars))
                current_blocks = []
                current_clause = None
            if current_clause is None:
                current_clause = block.text
            else:
                current_clause = current_clause + " > " + block.text
        else:
            current_blocks.append(block)
    if current_blocks:
        result.extend(make_chunks(current_blocks, current_clause, max_chars))
    return result


def check_numbering(blocks: list[Block]) -> list[str]:
    last_number = 0
    warnings: list[str] = []
    for block in blocks:
        if block.kind != "heading":
            continue
        match = re.match(r"§\s?(\d+)", block.text)
        if match is None:
            continue
        number = int(match.group(1))
        if last_number and number > last_number + 1:
            warnings.append(f"§{last_number} → §{number} (p. {block.page})")
        last_number = number
    return warnings


def context_text(chunk: Chunk, source: Source) -> str:
    parts = [source.insurer, source.product]
    if chunk.clause:
        parts.append(chunk.clause)
    return " | ".join(parts) + "\n\n" + chunk.text
