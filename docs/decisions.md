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

---

## 004 – Language of corpus, code and docs

**Context:** The corpus consists of AVB (Allgemeine Versicherungsbedingungen, general terms and conditions of German insurers), which are only available in German. Target users are insurance brokers and advisors in the DACH region. At the same time, the project is a portfolio piece that English-speaking clients should be able to evaluate.

**Options:**
1. Everything in German (docs, code, answers).
2. Replace the corpus with English insurance documents (e.g. UK/US policy wordings).
3. Keep the German corpus; code, docs and interfaces in English; accept questions in German or English (cross-lingual retrieval).

**Decision:** Option 3. Option 2 would lose the domain fit (German insurance law, DACH clients). Option 1 would exclude English-speaking reviewers.

**Consequences:**
- Answers are in the language of the question. Quotes stay in the original German, because the quote check compares them verbatim with the chunk text. An unverified translation may be shown next to the quote.
- The embedding model must map German chunks and English questions into the same vector space. This requires a multilingual model. Which one (Cohere Embed Multilingual vs. Titan Text Embeddings V2) is still open and will be decided in a separate entry, based on evals.
- Evals contain each question in German and in English; the README reports hit@5 per language.
- Lexical search (BM25, see 005) matches words, so English queries do not match German chunk text. How English queries are handled in lexical search is still open.

---

## 005 – Hybrid retrieval

**Context:** Vector search finds chunks with similar meaning, even when the wording differs (synonyms, compound words like "Fahrraddiebstahl" vs. "Diebstahl eines Fahrrads"). It can miss chunks where an exact term matters, e.g. a clause number, a defined term or a specific amount. Lexical search has the opposite strengths and weaknesses. BM25 is the standard ranking function for lexical search.

**Options:**
1. Vector search only (baseline).
2. Hybrid with Postgres full-text search (`tsvector`, `ts_rank_cd`, `german` dictionary): similar to BM25 but without IDF weighting; runs on RDS/Aurora.
3. Hybrid with the Python library `rank_bm25` (Apache 2.0): real BM25, in memory, independent of the database.
4. Hybrid with ParadeDB `pg_search` (Postgres extension): real BM25 in the database; probably AGPL-licensed and probably not available on RDS/Aurora (not verified).

**Decision:** Option 3. Vector search and BM25 run separately; the results are merged with Reciprocal Rank Fusion (RRF).

**Consequences:**
- RRF combines ranks, not scores: each chunk gets `1 / (k + rank)` from each list it appears in, summed (k = 60 as a starting value). The RRF score only reflects order, not how well a chunk fits the question. The refusal threshold ("not covered in the documents") therefore stays on the cosine distance of the best vector hit.
- The BM25 index lives in memory. It is built from all chunk texts at process start (CLI) or on every Lambda cold start.
- German text needs tokenisation and stemming before BM25 (e.g. a Snowball stemmer), otherwise "Fahrrads" does not match "Fahrrad".
- English queries do not match German text lexically (see 004); handling is still open.
- Evals compare vector only, BM25 only and hybrid (hit@5).