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

---

## 006 – Context for chunks

**Context:** A chunk on its own often doesn't say which insurer or product it belongs to ("Fahrräder sind bis 500 Euro versichert"). Retrieval and answers need that context, and users want to filter by insurer.

**Options:**
1. Metadata only: insurer and product as columns next to the chunk (filterable, but not part of the embedded text).
2. Cheap context: columns plus a short text prefix (insurer, product, clause) before embedding.
3. Contextual retrieval: an LLM writes a context sentence for every chunk before embedding.

**Decision:** Option 2. Insurer and product come from `sources.csv` (matched by file name) and are attached in `cli.py` during ingest; extraction does not need to know them. Option 3 only if the evals show that option 2 is not enough; then it becomes a measurable improvement in the README.

**Consequences:** `extract.py` stays independent of the document's metadata. The prefix is part of the embedded and BM25-indexed text, but not part of the quote check (quotes must come from the original chunk text).

---

## 007 – Chunking strategy revised (revises 002)

**Context:** 002 assumed § headings. The real AVBs use different numbering schemes (`§1`, `A1-6.2`, `A 1.2`, `A1 3.1`, `1.2.3`), contain tables of contents, page headers and footers, and are partly two-column. Chunking only at § does not work for them.

**Options:**
1. Keep 002 (§ only).
2. Fixed size with overlap: works on any document, but ignores the structure and cuts clauses.
3. Semantic chunking: more embedding calls, benefit for strongly structured documents unclear.
4. Structure from detected headings, with the chunk level derived from the numbering.

**Decision:** Option 4, with option 2 as fallback for text without detected headings.

**Consequences:**
- Cleanup (headers/footers, hyphenation, table of contents) is its own step (`cleanup.py`) between extraction and chunking.
- The numbering must increase; gaps (e.g. §23 → §25) are reported as warnings.
- A chunk gets the page it starts on.
- Long sections are split at the maximum length and keep their heading as metadata.
- Requires an extraction that detects headings and reading order (see 008).
- Addendum (08.12.): Soft hyphens (U+00AD) and the whitespace after them are removed in cleanup (`remove_soft_hyphens`). Before this they appeared in 379 of 2,588 chunks (48 % of the VHV Hausrat chunks): words split at a line break ("verein\xad bart") broke quote verification and BM25 matching.

---

## 008 – PDF extraction revised (revises 001)

**Context:** pypdf returns plain text per page: no font information to recognise headings and no reading order for two-column pages. A spike compared two alternatives on three PDFs with different layouts.

**Options:**
1. pdfplumber with layout rules (bold/large lines as headings, header/footer zones, column detection).
2. Docling (layout model that returns headings, reading order and cleaned text).

**Decision:** Docling. In the spike, pdfplumber detected 592 "headings" on the Haftpflichtkasse Hausrat PDF, mostly body text (median chunk 112 characters), and mixed lines from both columns. Docling returned the headings in the correct order and found 39 of the 40 § headings (§24 missed). Licences are permissive (code MIT, layout model Apache 2.0), so unlike PyMuPDF it is fine for client work. Docling is slower (up to about 100 s per PDF), which is acceptable because ingest runs offline, never in the Lambda.

**Consequences:**
- Convert each PDF once and cache the result as JSON in `data/converted/`, so chunking can be iterated quickly.
- Turn off OCR (the PDFs contain text); expected to reduce conversion time. About 43 s for the 53-page Hausrat PDF with OCR turned off (99 s with OCR), under 20 s for the other two
- Docling pulls in several GB (PyTorch): separate dependency group, not part of the API image or the normal CI tests. `cleanup.py` and `chunk.py` work on simple data (a list of blocks with text, type and page), not on Docling objects; only `extract.py` knows Docling.
- Docling does not solve everything: page headers leaked into the text and one § heading was missed. Cleanup and the numbering check stay necessary.

---

## 009 – Fallback for text without headings (revises 007)

**Context:** 007 names fixed size with overlap as the fallback for text without detected headings. The chunker splits only at block boundaries.

**Options:**
1. Split at block boundaries without overlap: same logic as for long sections, blocks stay whole.
2. Fixed size with overlap: keeps text around a split together, but cuts clauses and stores text twice.

**Decision:** Option 1. The fallback splits at block boundaries without overlap. Overlap is added only if the evals show that answers are lost at chunk boundaries. The rest of 007 still applies.

**Consequences:**
- Text without headings gets no clause; chunks are filled with whole blocks up to the maximum length, and a longer single block becomes its own chunk.
- An answer that spans two chunks may only be partly retrieved. The evals have to check for this.

---

## 010 – Embedding model (resolves the open point in 004)

**Context:** The corpus is German; questions come in German or English (see 004). The embedding model must map German chunks and English questions into the same vector space. Models may only run in the EU: an EU inference profile or in-region in eu-central-1, never a global profile.

**Options:**
1. Cohere Embed v4: multilingual, up to 128k tokens per text, output dimension configurable (256–1536), EU inference profile available.
2. Cohere Embed Multilingual v3: built for cross-lingual search, but only 512 tokens per text (long chunks plus prefix would be truncated) and no geo (EU) inference profile on Bedrock.
3. Amazon Titan Text Embeddings V2: in-region in eu-central-1, up to 8,192 tokens, cheaper; AWS documents that it is optimized for English and that cross-language queries return sub-optimal results.

**Decision:** Option 1. Option 2 fails the per-text token limit and the EU constraint. Option 3 is weak exactly where this project needs it: English questions against German chunks.

**Consequences:**
- Model ID `eu.cohere.embed-v4:0` in eu-central-1; the `global.` profile is not allowed.
- 1024 dimensions (default); smaller values can be tested in the evals.
- `input_type` is `search_document` for chunks and `search_query` for questions.
- Changing the model or the dimension means re-embedding all chunks and recalibrating the refusal threshold (see 003).

**Sanity check:** 1 question, 2 chunks (Haftpflichtkasse Hausrat), cosine distance to the correct vs. the wrong chunk: EN 0.457 vs. 0.694, DE 0.393 vs. 0.696. Cross-lingual retrieval works; English questions are about 0.06 further from the correct chunk, so the refusal threshold must be calibrated on both languages.

**Status:** Provisional. The DE/EN evals compare option 1 with option 3 to confirm the choice with data.

---

## 011 – Re-ingest replaces per file

**Context:** `avb ingest` will run many times: after improvements to cleanup and chunking, after a change of the embedding model (see 010), and when an insurer publishes a new AVB version. Running it twice must not duplicate chunks.

**Options:**
1. Skip files that already have rows: fast, but old chunks stay in the database after any change to the pipeline.
2. Rebuild the whole table on every run: simple, but one broken PDF takes all others down with it.
3. Replace per file: delete all rows of a file and insert the new chunks, in one transaction.

**Decision:** Option 3. The file name (`pdf.name`, as in `sources.csv`) identifies a document.

**Consequences:**
- Every run brings each file to the state of the current code. Running it twice gives the same row counts (verified: 440, 455, 255, 877, 318, 243 chunks after both runs).
- If inserting fails, the transaction is rolled back and the old rows of that file stay; other files are not affected.
- Every PDF is checked against `sources.csv` before anything is written, so a missing entry stops the run before the first insert.
- Each run re-embeds all chunks (a few cents for the current corpus). Skipping unchanged chunks (e.g. by a content hash) is only worth it if the corpus grows a lot.
- A renamed PDF counts as a new document; rows under the old name have to be deleted by hand.

---

## 012 – BM25 tokenization and candidates

**Context:** 005 chose `rank_bm25` and RRF. BM25 compares tokens, so German inflection, compounds and clause numbers need a decision. Clause numbers (e.g. `A1-6.9.2`) are the main reason for lexical search: users who ask for one expect that exact clause.

**Options:**
1. Lowercase and split into words only: "Fahrräder" does not match "Fahrrad".
2. Plus Snowball German stemming.
3. Plus compound splitting ("Fahrraddiebstahl" → "Fahrrad" + "Diebstahl"): more complex, benefit unclear before evals.
4. Store tokens in the database instead of tokenizing at start.

**Decision:** Option 2, tokens computed at start (not option 4).
- Lowercase, words (`\w+`) stemmed with Snowball German (`snowballstemmer`, which uses the C library `PyStemmer` when installed).
- Clause numbers (`a1-6.9.2`) and dotted numbers (`6.9.2`, `1.000`) are added as whole tokens, unstemmed, next to their parts. A whole number is rare, so an exact match gets a high score.
- The indexed text is `context_text` (prefix + chunk), the same text that is embedded (006).
- The index is built in memory from the database at start; tokens are not stored. Tokenizing about 2,600 chunks takes 0.05 s with PyStemmer (4.9 s in pure Python), building the index 0.03 s. Stored tokens would go stale whenever the tokenizer changes.
- Hybrid search takes 50 candidates from each list before RRF. BM25 only returns chunks with a score above 0.
- Every hit gets the cosine distance to the question (`fetch_hits`), also hits found only by BM25, so the refusal threshold (005) works in every mode.

**Consequences:**
- "Fahrrad", "Fahrrads" and "Fahrräder" match; "versichert" and "Versicherung" do not; compounds stay whole, so BM25 misses "Fahrraddiebstahl" ↔ "Diebstahl von Fahrrädern".
- English questions get no BM25 hits; hybrid search then equals vector search.
- Numbers written with spaces ("A 4.2.1", "A1 3.1") only match by their dotted part.
- A first manual check with three questions showed a weakness of plain RRF: in both cases where only one list had the right chunk (vector for the compound question, BM25 for `A1-6.9.2`), hybrid search lost it. RRF rewards chunks that appear in both lists; rank 1 in one list (1/61) loses to middle ranks in both (e.g. 1/64 + 1/80). Weighted RRF, the number of candidates, compound splitting and routing clause-number questions to BM25 are compared in the evals; no tuning on three questions.

---

## 013 – Answer generation and quote verification

**Context:** `avb ask` must answer from the retrieved chunks with quotes that can be checked against the original text (004, 006), and refuse when the documents do not cover the question (005). Models may only run in the EU.

**Options:**
1. Free-text answer, quotes extracted afterwards: easy to prompt, hard to parse reliably.
2. JSON requested in the prompt: often works, but nothing enforces the format.
3. Tool use with a forced tool (`toolChoice`) and a JSON schema (answer, not_in_documents, citations with source number and quote) via the Bedrock Converse API.

**Decision:** Option 3 with `eu.anthropic.claude-sonnet-4-6`, temperature 0.
- Model: Sonnet 4.6 is the newest Sonnet this account can use in eu-central-1 (checked 08.12.: Sonnet 5, Sonnet 5.5, Haiku 5.5 and Sonnet 4.5 not available). Haiku 4.5 is compared in the evals.
- Sources are numbered `[1]`…`[k]` in the prompt; a citation refers to a source number. Numbers outside 1…k count as unverified (no `hits[-1]` for source 0).
- Quote verification: a quote is verified if, after collapsing whitespace and trimming, it is a substring of the original chunk text (without prefix). Empty quotes are never verified.
- Refusal: if the smallest distance among the hits is above `MAX_DISTANCE` (0.65, provisional), the model is not called. The threshold is calibrated in the evals; `--retrieve-only` prints hits without refusal for that purpose.

**Consequences:**
- First run (3 questions): refusal worked ("wie alt bist du?", best hit 0.744); quotes in German also for English questions.
- Quotes with "[...]" are not verified; the model sometimes uses them despite the prompt. Whether to allow split quotes (all parts in the same chunk, in order) is decided by the citation accuracy in the evals.
- Only the `citations` field is verified. Quotes the model writes into the answer text are not checked; open for W2 (forbid quotes in the answer text or check them too).
- Answers are only as good as the retrieved chunks: with hybrid search the German bicycle question lost the Haftpflichtkasse clause C1, and the answer wrongly said Haftpflichtkasse does not cover bicycle theft (see 012).
- Results vary slightly between runs even at temperature 0; accuracy is measured over the full eval set, not single runs.

---

## 014 Refusal threshold: MAX_DISTANCE = 0.70, the model decides borderline cases

**Date:** 2026-12-10
**Status:** accepted (provisional until the eval set has harder refusal questions)

**Context.** The app refuses without calling the model when the best hit's
cosine distance is above `MAX_DISTANCE`. The model can also refuse via
`not_in_documents`. We needed to decide how much of the refusal work the
threshold should do.

**Evidence** (hybrid mode, 26 answerable + 5 refusal questions, DE and EN,
results `2026-12-10_0739.json` and `answers_2026-12-10_1554.json`):

| threshold | DE correct / wrong refusals | EN correct / wrong refusals |
|---|---|---|
| 0.62–0.64 | 4/5 · 1/26 | 4/5 · 1/26 |
| 0.66 | 3/5 · 0/26 | 4/5 · 1/26 |
| 0.70 | 2/5 · 0/26 | 2/5 · 0/26 |

- The answerable question lost at 0.62–0.66 is q17, an exact clause-number
  question (best distance 0.650 DE / 0.688 EN). Clause numbers carry little
  meaning for the embedding, so exact questions get high vector distances
  even when BM25 finds the right chunk. A lower threshold penalizes this
  whole question type, not one outlier.
- With the threshold ignored, the model refused 5/5 refusal questions in both
  languages, including q29 (distance 0.529), which no usable threshold catches.
- The model answered q17 EN correctly with a verified quote, although the
  0.65 threshold would have refused it.

**Decision.** `MAX_DISTANCE = 0.70`. The threshold only catches clearly
off-topic questions and saves the model call. The model decides borderline
cases via `not_in_documents`.

**Consequences.**
- No answerable question in the eval set is refused by the threshold.
- More questions reach the model, at slightly higher cost per off-topic question.
- Correct refusals now depend on the model. The answer eval
  (`evals/run_answer_evals.py`) has to show this on every prompt or model change.

**Open.**
- All 5 refusal questions are clearly out of domain. Add 2–3 in-domain
  questions the documents don't cover (e.g. loss of a watch at VHV) and
  re-check.
- Refusal ignores BM25: an exact clause-number hit could bypass the threshold.
- Flag and text can disagree (q25 DE: `not_in_documents` true, text says "Ja";
  q24 EN: answered with another insurer). Prose is not checked.
  - Unverified quotes are detected but still shown: q09 DE/EN invented an
  "Exklusiv-Tarif … 10 Prozent" sentence that exists nowhere in hausrat_vpv.pdf;
  the answer text repeats it. Handling (warn / drop / retry) is a separate decision.

---

## 015 – Answer correctness: LLM judge against reference answers

**Context:** The answer eval measures form, not content. Quote verification proves that a quote exists in its chunk; "expected source cited" proves that the right page was used. Neither shows whether the answer is right: q34 EN said a dog is covered by DEVK private liability (it is not), with three verified quotes and the expected page cited. Every planned change to retrieval and prompt changes the answers, so correctness needs a number.

**Options:**
1. Keep the existing metrics: cheap, but blind to wrong answers built from real quotes.
2. Grade every answer by hand: most reliable, but 58 answers per run makes it too slow to repeat after each change.
3. Key facts by string match (e.g. "15.000" must appear): deterministic, but fails on paraphrases, other number formats and yes/no answers.
4. LLM judge against the retrieved chunks (faithfulness): checks that the answer follows from its sources, but not that the sources were the right ones; a wrong answer from the wrong chunk can pass.
5. LLM judge against hand-written reference answers: checks the content; quality depends on the reference answers and on the judge.

**Decision:** Option 5.
- Each answerable question in `questions.jsonl` gets an `answer_key`: one or two sentences with the result (yes/no/amount) and the decisive condition, written by hand from the PDFs. Refusal questions have none (`load_questions` reads it with `.get`).
- `evals/judge_answers.py` grades stored answers without regenerating them: `eu.anthropic.claude-sonnet-4-6`, temperature 0, forced tool `grade` with `reason` before `verdict` (`correct` | `partial` | `incorrect`), so the model weighs before it decides.
- The judge compares only with the reference answer, not with the documents or its own knowledge. Page numbers, style and per-tariff details beyond the core do not count. Any contradiction is `incorrect`, including a false "not in the documents"; a missing decisive condition or a missing insurer in a comparison is `partial`. When unsure, the stricter verdict.
- Results are saved as `judged_<answers timestamp>.json`; `correctness_counts` (in `evaluate.py`, tested) computes the numbers per language.

**Consequences:**
- Validation: 10 answers labelled by hand before the judge ran (`evals/human_labels.jsonl`), chosen to cover all three verdicts and known problem cases. Agreement 9/10. The one disagreement (q09 DE) was the judge being more lenient: the core (EUR 500) was right, but the answer added an invented "Exklusiv: 10 %" claim. A judge that only compares with the reference cannot see claims the reference does not mention; quote verification flags that case (unverified quote). The two metrics complement each other.
- First run (answers from 2026-12-12): correct DE 9/29, EN 10/29; partial 10/29 each; incorrect DE 10/29, EN 9/29. "Expected source cited" (22/29) overstated quality.
- Causes of the 19 incorrect answers: add-on or product confused with base cover (7), false "not in the documents" (7), insurers missing in comparison questions (3), invented content (1), judge inconsistent with its own rubric (1, q15 EN: too strict).
- Every change to retrieval or prompt is measured with hit@5 and judged correctness.
- The reference answers are the ground truth; an error in one becomes an error in the metric, so they are checked against the PDFs when changed.
- With 29 questions one question is about 3.5 points; differences of one or two questions are noise.
- Cost: 58 judge calls per run (estimated EUR 1–2).
- Open: a stricter combined metric (correct and all quotes verified) to cover what the judge cannot see; re-check agreement on new cases after any change to the judge prompt.