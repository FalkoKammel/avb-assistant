import re

from avb.extract import Block


def text_with_normalized_numbers(text: str) -> str:
    return re.sub(r"\d+", "#", text)


def is_candidate(block: Block) -> bool:
    return (
        block.kind == "text"
        and len(block.text) <= 40
        and re.search(r"\d", block.text) is not None
    )


def is_merge_candidate(previous: Block, current: Block) -> bool:
    return (
        previous.kind == "text"
        and current.kind == "text"
        and re.search(r"[A-Za-zÄÖÜäöüß]-$", previous.text) is not None
    )


def page_offsets(block: Block) -> set[int]:
    return {int(number) - block.page for number in re.findall(r"\d+", block.text)}


def remove_repeated(blocks: list[Block]) -> list[Block]:
    """Remove running page headers and footers.

    Candidates are short text blocks with a number. Candidates that are equal
    once digits are normalised form a group. A group is a header/footer if it
    spans at least 3 pages and one number in every block runs with the page,
    i.e. number minus page is the same for all blocks (HR 4 on page 3, HR 5 on
    page 4, ...). Repeated content like "A1-2.3 findet keine Anwendung." has
    numbers unrelated to the page and is kept.
    """
    groups: dict[str, list[Block]] = {}
    for block in blocks:
        if is_candidate(block):
            normalized = text_with_normalized_numbers(block.text)
            groups.setdefault(normalized, []).append(block)

    running: set[str] = set()
    for normalized, group in groups.items():
        pages = {block.page for block in group}
        common = set.intersection(*(page_offsets(block) for block in group))
        if len(pages) >= 3 and common:
            running.add(normalized)

    return [
        block
        for block in blocks
        if not (
            is_candidate(block) and text_with_normalized_numbers(block.text) in running
        )
    ]


def merge_hyphenated(blocks: list[Block]) -> list[Block]:
    result: list[Block] = []
    for block in blocks:
        if result and is_merge_candidate(result[-1], block):
            previous = result[-1]
            if re.match(r"(und|oder|bzw\.|sowie)\b", block.text) is not None:
                merged_text = previous.text + " " + block.text
            elif block.text[0].islower():
                merged_text = previous.text[:-1] + block.text
            else:
                merged_text = previous.text + block.text
            result[-1] = Block(text=merged_text, page=previous.page, kind="text")
        else:
            result.append(block)
    return result


CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f]")
SOFT_HYPHEN = re.compile(r"\xad\s*")
TOC_TITLES = {"inhaltsverzeichnis", "inhalt"}


def remove_control_chars(blocks: list[Block]) -> list[Block]:
    result: list[Block] = []
    for block in blocks:
        text = CONTROL_CHARS.sub(" ", block.text)
        text = re.sub(r" {2,}", " ", text).strip()
        if text:
            result.append(Block(text, block.page, block.kind))
    return result


def remove_soft_hyphens(blocks: list[Block]) -> list[Block]:
    return [
        Block(text=SOFT_HYPHEN.sub("", block.text), page=block.page, kind=block.kind)
        for block in blocks
    ]


def is_toc_heading(block: Block) -> bool:
    return block.kind == "heading" and block.text.strip().lower() in TOC_TITLES


def remove_table_of_contents(blocks: list[Block]) -> list[Block]:
    result: list[Block] = []
    in_toc = False
    for block in blocks:
        if is_toc_heading(block):
            in_toc = True
            continue
        if block.kind == "heading":
            in_toc = False
        if not in_toc:
            result.append(block)
    return result
