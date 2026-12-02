from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass
class Block:
    text: str
    page: int
    kind: Literal["heading", "text", "table"]


def convert(pdf: Path, cache_dir: Path):
    from docling_core.types.doc.document import DoclingDocument

    cache_dir.mkdir(exist_ok=True)
    target = cache_dir / f"{pdf.stem}.json"
    if target.exists():
        return DoclingDocument.load_from_json(target)

    from docling.datamodel.base_models import InputFormat  # pyright: ignore[reportMissingImports]
    from docling.datamodel.pipeline_options import PdfPipelineOptions  # pyright: ignore[reportMissingImports]
    from docling.document_converter import DocumentConverter, PdfFormatOption  # pyright: ignore[reportMissingImports]

    options = PdfPipelineOptions(do_ocr=False)
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )
    doc = converter.convert(str(pdf)).document
    doc.save_as_json(target)
    return doc


def to_blocks(doc) -> list[Block]:
    from docling_core.types.doc.labels import DocItemLabel

    blocks: list[Block] = []
    for item, _level in doc.iterate_items():
        label = getattr(item, "label", None)
        text = getattr(item, "text", None)
        page = item.prov[0].page_no if getattr(item, "prov", None) else 0
        # table of contents and images without text, header and footer
        if label in (
            DocItemLabel.DOCUMENT_INDEX,
            DocItemLabel.PICTURE,
            DocItemLabel.PAGE_HEADER,
            DocItemLabel.PAGE_FOOTER,
        ):
            continue
        if label == DocItemLabel.TABLE:
            markdown = item.export_to_markdown(doc=doc)
            blocks.append(Block(text=markdown, page=page, kind="table"))
            continue
        if not text:
            continue
        if label == DocItemLabel.SECTION_HEADER:
            blocks.append(Block(text, page, kind="heading"))
        else:
            blocks.append(Block(text, page, kind="text"))
    return blocks
