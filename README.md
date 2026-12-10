# LLM data curation

A Python pipeline for cleaning small text corpora before a training or retrieval experiment. Given a JSONL file with `id` and `text`, it writes accepted records and a separate audit that records why each row was kept or dropped. No dependencies outside the standard library.

## Try it

```sh
PYTHONPATH=src python -m curate.pipeline data/demo.jsonl --output-dir out/demo
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python eval/ablation.py --check
```

The CLI requires a new output directory. `clean.jsonl` contains the original kept records; `audit.jsonl` contains IDs, guessed languages, decisions, and duplicate links, without document text. Use opaque IDs. The input may contain extra fields, which are copied unchanged into the kept records; the filter only checks `text`.

## How it works

1. Flag email-shaped and long digit patterns; reject unsupported language guesses and simple quality problems.
2. Find exact matches after lowercasing and normalizing whitespace.
3. Hash word 5-shingles into deterministic MinHash signatures. Locality-sensitive hashing (LSH) compares only pairs that share a band. An exact Jaccard check then rejects candidate matches below the 0.75 threshold. In input order, keep the first qualifying representative rather than deleting through transitive links.

## What the experiment measured

The benchmark generates 240 synthetic documents by making short edits to 40 seeded source strings. The reference checks all 28,680 pairs and finds 91 pairs at Jaccard >= 0.75. The table measures how many of those reference pairs the LSH candidate step retrieves before input-order selection.

| Bands (60 hashes total) | Candidate comparisons | Matches found | Missed |
| ---: | ---: | ---: | ---: |
| 10 | 219 | 89/91 | 2 |
| 15 (pipeline default) | 385 | 91/91 | 0 |
| 20 | 500 | 91/91 | 0 |
| 30 | 588 | 91/91 | 0 |

Fifteen bands reduced the candidate comparisons by 98.7% while finding every reference pair in this run. Ten bands missed two pairs. This is not a runtime speedup measurement, and the same synthetic data was used to compare and pick the settings. Recall on real corpora is unknown.

## Limits

The filters are rules, not a privacy guarantee: they miss names, addresses, and other personal details and may flag ordinary numbers. Arabic is guessed from script; English and Italian use short word lists. Near-duplicate detection catches overlapping text, not paraphrases, and can miss pairs. The pipeline holds the corpus in memory, and large buckets can still generate many pairs. Use synthetic examples for the demo; do not assume its output is safe to publish or train on.

Built with AI assistance.
