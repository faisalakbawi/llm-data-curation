"""Filter and deduplicate a JSONL corpus, preserving the first accepted row."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from .filters import exact_hash, guess_language, pii_hits, quality_issues
from .minhash import _hash_coeffs, jaccard, lsh_candidates, minhash_signature, shingles


def curate(rows, *, languages=("ar", "en", "it"), threshold=0.75,
           num_hashes=60, bands=15, seed=42):
    """Return accepted records, metadata-only audit and candidate counts."""
    if not 0 < threshold <= 1:
        raise ValueError("threshold must be in (0, 1]")
    if bands < 1 or num_hashes < bands or num_hashes % bands:
        raise ValueError("num_hashes must be a positive multiple of bands")
    audit, hashes, clean, grams = {}, {}, {}, {}
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"] or not isinstance(row.get("text"), str):
            raise ValueError("records must have a nonempty string id and a string text")
        key, text = row["id"], row["text"]
        if key in seen:
            raise ValueError("record IDs must be unique")
        seen.add(key)
        lang = guess_language(text)
        audit[key] = {"id": key, "language_guess": lang}
        sensitive, quality = pii_hits(text), quality_issues(text)
        digest = exact_hash(text)
        if sensitive:
            audit[key].update(status="pii_pattern", reasons=sensitive)
        elif lang not in languages:
            audit[key].update(status="language")
        elif quality:
            audit[key].update(status="quality", reasons=quality)
        elif digest in hashes:
            audit[key].update(status="exact_duplicate", matched_id=hashes[digest])
        else:
            hashes[digest], clean[key], grams[key] = key, row, shingles(text)
    coeffs = _hash_coeffs(num_hashes, seed)
    candidates = lsh_candidates({k: minhash_signature(s, coeffs) for k, s in grams.items()}, bands)
    adjacent = defaultdict(set)
    for a, b in candidates:
        adjacent[a].add(b)
        adjacent[b].add(a)
    kept, ranks = {}, {k: i for i, k in enumerate(clean)}
    for key, row in clean.items():
        for other in sorted(adjacent[key].intersection(kept), key=ranks.__getitem__):
            score = jaccard(grams[key], grams[other])
            if score >= threshold:
                audit[key].update(status="near_duplicate", matched_id=other, jaccard=round(score, 4))
                break
        else:
            kept[key] = row
            audit[key].update(status="kept")
    # Audit references for exact duplicates must also resolve if their first
    # copy was eliminated by the near-duplicate check.
    for event in audit.values():
        if event["status"] == "exact_duplicate":
            source = audit[event["matched_id"]]
            if source["status"] == "near_duplicate":
                event["kept_representative_id"] = source["matched_id"]
    return list(kept.values()), list(audit.values()), {
        "rows": len(seen), "decisions": dict(Counter(a["status"] for a in audit.values())),
        "lsh_candidates": len(candidates), "all_clean_pairs": len(clean) * (len(clean) - 1) // 2,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    with args.input.open(encoding="utf-8") as source:
        try:
            kept, audit, stats = curate(json.loads(line) for line in source if line.strip())
        except ValueError as exc:
            parser.error(str(exc))
    try:
        args.output_dir.mkdir(parents=True)
    except FileExistsError:
        parser.error("output directory already exists; choose a new one")
    for name, records in (("clean.jsonl", kept), ("audit.jsonl", audit)):
        with (args.output_dir / name).open("x", encoding="utf-8") as dest:
            for rec in records:
                dest.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    main()
