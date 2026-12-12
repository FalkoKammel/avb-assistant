# Sources

The documents in the corpus are listed in `sources.csv`.

## Version column

`version` is the "Stand" the insurer prints on the document (`YYYY-MM`, or `YYYY`), not the date in the file name or a print code in the footer. For DEVK this means `2024-06` for Hausrat ("Stand 01.06.2024", footer code `41018/08/2024`) and `2016-02` for Privathaftpflicht ("Stand 01.02.2016", footer code `41064/07/2023`).

The two VHV rows do not follow this yet (their PDFs print a different Stand than `sources.csv` says).

## Excluded sources

Removed from `sources.csv` because `scripts/download.py` cannot fetch them. Retry later.

| Insurer | Product | Version | URL | Failure |
|---|---|---|---|---|
| Allianz | hausrat | 2019-10 | https://goa-cdeportale.allianz.de/PSV/--2/PSV--2502Z0.pdf.download.pdf | 403 Forbidden |
| Allianz | privathaftpflicht | unknown | https://goa-cdeportale.allianz.de/PHA/--2/PHA--2602Z0.pdf.download.pdf | 403 Forbidden |
| Zurich | hausrat | 2026-04 | https://www.zurich.de/-/media-assets/project/zurich-headless/germany/br/documents/versicherungsbedingungen/hausratversicherung_vb_2026_04.pdf | HTML instead of PDF |
| Zurich | privathaftpflicht | 2025-04 | https://www.zurich.de/-/media-assets/project/zurich-headless/germany/br/documents/verbraucherinformationen/212230922_bedingungen-und-risikobeschreibungen-privatschutz-privathaftpflicht_2025_04.pdf | HTML instead of PDF |
| Zurich | privathaftpflicht | 2025-04 | https://www.zurich.de/-/media-assets/project/zurich-headless/germany/br/documents/verbraucherinformationen/212230912_versicherungsbedingungen-privatschutz-haftpflicht_2025_04.pdf | HTML instead of PDF (second candidate URL) |

## Known problems

- Haftpflichtkasse privathaftpflicht (still listed): on 2026-12-12 `landingpage.vema-eg.de` did not resolve, so a fresh download fails for this file. `download.py` exits 0 only where `data/phv_haftpflichtkasse.pdf` already exists.
