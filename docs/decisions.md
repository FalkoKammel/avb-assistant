# Decisions

Each entry: context, options, decision, consequences. Newest at the bottom. Entries are never deleted; a reversed decision gets a new entry that references the old one.

---

## 001 – PDF library

**Context:** Text extracted from the AVB PDFs has to keep its page number, so that answers can cite the page.

**Options:**
- pypdf (BSD license): pure Python, text per page, solid; layout is partly lost.
- PyMuPDF: faster and more accurate layout, but AGPL license. Using it in client or network-facing software can require publishing your own source code or buying a commercial license.
- pdfplumber (MIT license): strong for tables, but slower.
- Amazon Textract (OCR): only needed for scanned PDFs; costs per page.

**Decision:** pypdf. Permissive license, no native dependencies (easy to package in a Lambda container), and AVBs are text-based PDFs.

**Consequences:** Scanned PDFs are not supported. Extraction lives in its own module (`extract.py`), so the library can be swapped later if extraction quality turns out to be a problem.

---

## 002 – Chunking strategy

**Context:** AVBs have to be split so that each search hit is understandable on its own and can be cited cleanly by clause.

**Options:**
- Fixed size (e.g. 500 tokens with overlap): simple, but cuts clauses at arbitrary points.
- One chunk per paragraph: small and precise, but a paragraph often only makes sense together with the rest of its § (e.g. a payout limit without the clause it limits).
- One chunk per § with a maximum length: follows the structure of AVBs; quotes stay inside their § chunk.
- Semantic chunking (split where the meaning between sentences changes, based on embeddings): more complex and adds embedding calls during ingest; benefit for strongly structured documents unclear.

**Decision:** One chunk per §, split into several chunks with the same clause if a § exceeds the maximum length.

**Consequences:** Depends on § headings being recognisable in the extracted text. Long § are split, but each part keeps its § heading as metadata. The per-paragraph strategy is kept so both can be compared in the evals.

---

## 003 – Distance metric and index

**Context:** To find the chunks relevant to a question, the question's embedding is compared with the chunk embeddings stored in Postgres (pgvector). This needs a distance metric and a decision on whether to use a vector index.

**Options for the metric:** cosine distance, L2 (Euclidean) distance, inner product. Text embedding models are usually trained for cosine similarity; for normalised vectors all three give identical rankings.

**Options for the index:** no index (exact search), HNSW or IVFFlat (approximate search). With around 2,000 chunks, exact search takes milliseconds and always returns the true top k. Approximate indexes only pay off for much larger data sets and can miss some of the true top k.

**Decision:** Cosine distance (`<=>`), no index.

**Consequences:** If the corpus grows to a size where exact search gets slow, add an HNSW index and check recall in the evals. The refusal threshold ("not covered in the documents") is a cosine distance; if the metric ever changes, the threshold has to be recalibrated.