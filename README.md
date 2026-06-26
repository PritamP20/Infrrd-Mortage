# DocCompiler-Lite + PTT
**InfrX 2026 Hackathon — Problem Statement B**
*Team Noobda · REVA University, Bengaluru*

> "Give structure to the blob, efficiently."

---

## What we built

A system that takes a large, unstructured multi-page mortgage loan PDF (100–2,000 pages) and gives it structure in two ways:

1. **Logical Pagination** — splits the blob into individual document instances with exact start/end pages, including telling apart multiple instances of the same document type back-to-back (e.g. 3× Form 1040, 9× paystubs, 7× bank statements)
2. **Table Recovery** — reconstructs tables that span page boundaries using Probabilistic Table Threading (PTT), a 5-signal Naive Bayes belief graph that decides whether two adjacent table fragments belong to the same logical table

---

## 5-Stage Pipeline

```
Raw PDF (scan / native / mixed)
        │
        ▼
┌──────────────────────────────────────────────────────┐
│  STAGE 1 — EXTRACTION                                │
│  extract.py                                          │
│  • Pass 1: pdfplumber  → digital pages (free, fast)  │
│  • Pass 2: Tesseract OCR → scanned pages (free)      │
│  • Pass 3: GPT-4o-mini VLM → only pages where        │
│            Tesseract got < 80 chars (table-heavy)    │
└──────────────────────────┬───────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────┐
│  STAGE 2 — CLASSIFICATION                            │
│  classify.py  (3-tier cascade)                       │
│                                                      │
│  Page text                                           │
│    │                                                 │
│    ├─ carry-forward (body of known doc)  [free]      │
│    ├─ keyword heuristic ≥ 0.6 confidence [free]      │
│    └─ GPT-4o-mini LLM (ambiguous only)  [~19% pages] │
│                                                      │
│  Output: doc_type + confidence + method per page     │
└──────────────────────────┬───────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────┐
│  STAGE 3 — SEGMENTATION                              │
│  segment.py  (6 deterministic boundary signals)      │
│                                                      │
│  Walks pages in order. At each adjacent pair A→B:    │
│  1. doc_type_changed    → always a new document      │
│  2. attr_changed        → account/period/year differs│
│  3. known_length_hit    → W2=1pg, paystub=1pg        │
│  4. balance_break       → ending ≠ opening balance   │
│  5. new_doc_header      → different bank institution  │
│  6. chapter_break       → new chapter/story header   │
│                                                      │
│  Output: DocumentInstance list with start/end pages  │
└──────────────────────────┬───────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────┐
│  STAGE 4 — TABLE STITCHING  (PTT)                    │
│  stitch.py  (Naive Bayes over 5 signals)             │
│                                                      │
│  For each adjacent fragment pair:                    │
│  • header similarity      (weight 1.2)               │
│  • column fingerprint     (weight 1.1)               │
│  • value type continuity  (weight 1.0)               │
│  • spatial flow           (weight 1.8 — best signal) │
│  • subtotal pattern       (weight 1.5 — negative)    │
│                                                      │
│  P(same_table) = sigmoid(log_prior + Σ weight×LLR)   │
│  P ≥ 0.75 → merge  |  P < 0.30 → reject             │
└──────────────────────────┬───────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────┐
│  STAGE 5 — RENDER                                    │
│  Structured JSON with doc instances + stitched tables│
└──────────────────────────────────────────────────────┘
```

---

## How pagination works

The key question for logical pagination is: **does page B start a new document?**

This is answered by 6 deterministic signals checked between every adjacent page pair — no probability, no scoring, just rules:

| Signal | Catches |
|--------|---------|
| `doc_type_changed` | W2 → Bank Statement |
| `attr_changed` | account `...1234` → `...5678`, tax year 2022 → 2023 |
| `known_length_hit` | W2 always 1 page, paystub always 1 page |
| `balance_break` | ending balance ≠ next page's opening balance |
| `new_doc_header` | "Chase" → "Bank of America" |
| `chapter_break` | "Chapter 3" heading or new story title |

The `distinguishing_attr` on each instance is what separates 3× Form 1040 into three separate years, or 7× bank statements into seven separate months.

---

## How table stitching works (PTT)

Table stitching is the only probabilistic part of the system. Two bank statement pages can look similar even if they're from different tables, so hard rules don't work here — Naive Bayes fuses partial evidence from 5 signals:

```
log_odds_posterior = log_odds_prior + Σ weight_i × LLR_i
P(same_table) = sigmoid(log_odds_posterior)
```

Each signal is modeled as a Gaussian. The log-likelihood ratio (LLR) of each signal shifts the prior up (evidence for same table) or down (evidence for different table). Spatial column alignment is the strongest signal (weight 1.8) — if column X-positions match across the page break, it's almost certainly the same table continuing.

---

## Results — pkg_000003 (172 pages)

| Metric | Value |
|--------|-------|
| Page-level accuracy | **91.9%** (158/172 pages) |
| Document instances found | 39 |
| Correct instances | 24/32 (75%) |
| bank_stmt_checking | 100% |
| paystub | 100% |
| urla_1003 | 100% |
| Stitched tables | 63 logical tables from 183 fragments |
| Total pipeline cost | ~$0.005 |
| Pipeline time | ~210s (mostly VLM on 107 scanned pages) |

**Main errors:** `brokerage_stmt` confused as `bank_stmt_checking` (visually similar), `du_findings` ↔ `lpa_feedback` (same concept, different label name), filler pages on p1–p4 misclassified as real doc types.

---

## Document types supported (27)

| label_id | key | section |
|---|---|---|
| 0 | urla_1003 | application |
| 1 | form_1008 | application |
| 2 | loan_estimate | disclosures |
| 3 | closing_disclosure | disclosures |
| 4 | paystub | income |
| 5 | w2 | income |
| 6 | voe | income |
| 7 | form_1040 | income |
| 8 | schedule_1 | income |
| 9 | schedule_c | income |
| 10 | bank_stmt_checking | assets |
| 11 | bank_stmt_combo | assets |
| 12 | brokerage_stmt | assets |
| 13 | check_image | assets |
| 14 | deposit_receipt | assets |
| 15 | credit_report | credit |
| 16 | du_findings | underwriting |
| 17 | lpa_feedback | underwriting |
| 18 | purchase_contract | property |
| 19 | purchase_addendum | property |
| 20 | options_addendum | property |
| 21 | email_correspondence | misc |
| 22 | letter_of_explanation | misc |
| 23 | gift_letter | misc |
| 24 | insurance_declaration | property |
| 25 | loan_summary | underwriting |
| 26 | filler | misc |

---

## Efficiency story

| Stage | AI used? | Detail |
|---|---|---|
| Digital page extraction | No | pdfplumber — free, deterministic |
| Scanned page extraction | Tesseract first (free) | VLM only if Tesseract got < 80 chars |
| Classification | Heuristic first (free) | LLM only for ~19% of pages |
| Segmentation | No | 6 deterministic if/else rules |
| PTT 5-signal scoring | No | Pure math (Bayesian formula) |
| LLM arbiter | 0% in pkg_000003 | Only uncertain table boundary edges |
| **Total LLM cost (172 pages)** | **~$0.005** | |

At 2,000-page scale: most pages never touch a paid model. Tesseract handles plain scanned text for free. LLM classification is triggered on < 20% of pages. The expensive VLM is reserved for pages where Tesseract produced almost no output.

---

## Repository structure

```
src/
├── extraction/
│   ├── extract.py          # Stage 1 — pdfplumber + Tesseract + VLM hybrid
│   └── run_extraction.py   # CLI runner
├── classification/
│   ├── classify.py         # Stage 2 — 3-tier cascade classifier
│   └── eval_classify.py    # Accuracy evaluation vs labels.json
├── segmentation/
│   ├── segment.py          # Stage 3 — 6-signal boundary detection
│   └── reorder.py          # Optional: reorder shuffled pages by doc type
├── stitching/
│   └── stitch.py           # Stage 4 — PTT Naive Bayes table stitcher
├── pipeline/
│   ├── run_pipeline.py     # Full 5-stage orchestrator
│   └── cascade.py          # Cost/escalation tracking

DataSet/
├── pkg_000000/             # 200-page sample + labels.json ground truth
├── pkg_000001/
└── pkg_000005/             # 6 packages total

run.sh                      # One-command runner (API key baked in)
Algorithm.md                # Full architecture reference doc
Problem_statement.md        # PS B brief from Infrrd
```

---

## Setup & usage

```bash
# Install dependencies
pip install pdfplumber pdf2image pytesseract openai numpy Pillow pypdf
brew install tesseract poppler   # macOS

# Run full pipeline on a package
./run.sh pipeline pkg_000003

# Or directly
python3 src/pipeline/run_pipeline.py --pkg DataSet/pkg_000003

# Evaluate classifier accuracy vs ground truth
./run.sh eval pkg_000003
```

The `run.sh` script has the OpenAI API key baked in. For scanned pages, VLM is triggered automatically when Tesseract returns insufficient text.

---

## Honest limits

- `brokerage_stmt` and `bank_stmt_checking` look very similar — classifier confuses them
- `du_findings` vs `lpa_feedback` are the same document called by two different names
- Filler pages at the start of a package sometimes get classified as real doc types (pdfplumber extracts partial text from cover pages)
- VLM speed: 107 scanned pages take ~3 min at 25 concurrent requests — bottleneck is OpenAI rate limits, not our code
- No support for rotated or upside-down scanned pages
