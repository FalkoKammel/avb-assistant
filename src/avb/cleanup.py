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


def remove_repeated(blocks: list[Block]) -> list[Block]:
    result: list[Block] = []
    pages_by_text: dict[str, set[int]] = {}
    for block in blocks:
        if is_candidate(block):
            normalized = text_with_normalized_numbers(block.text)
            pages = pages_by_text.setdefault(normalized, set())
            pages.add(block.page)

    for block in blocks:
        if not is_candidate(block):
            result.append(block)
        else:
            normalized = text_with_normalized_numbers(block.text)
            if not len(pages_by_text[normalized]) >= 3:
                result.append(block)
    return result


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
TOC_TITLES = {"inhaltsverzeichnis", "inhalt"}


def remove_control_chars(blocks: list[Block]) -> list[Block]:
    result: list[Block] = []
    for block in blocks:
        text = CONTROL_CHARS.sub(" ", block.text)
        text = re.sub(r" {2,}", " ", text).strip()
        if text:
            result.append(Block(text, block.page, block.kind))
    return result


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
