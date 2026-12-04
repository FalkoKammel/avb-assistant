from pathlib import Path

import pytest

from avb.sources import Source, load_sources, source_for

CSV = """insurer,product,version,file,url
VHV,hausrat,2024,hausrat_vhv.pdf,https://example.com/a.pdf
VPV,phv,2023,phv_vpv.pdf,https://example.com/b.pdf
"""


@pytest.fixture
def sources_csv(tmp_path):
    target = tmp_path / "sources.csv"
    target.write_text(CSV, encoding="utf-8")
    return target


def test_load_sources(sources_csv):
    result = load_sources(sources_csv)
    assert result["phv_vpv.pdf"] == Source("VPV", "phv", "2023")
    assert len(result) == 2


def test_source_for_finds_source(sources_csv):
    sources = load_sources(sources_csv)
    source = source_for(Path("data/hausrat_vhv.pdf"), sources)
    assert source == Source("VHV", "hausrat", "2024")


def test_raises_on_source_for_unknown_pdf():
    with pytest.raises(ValueError):
        source_for(Path("data/unknown.pdf"), {"test": Source("test", "test", "test")})
