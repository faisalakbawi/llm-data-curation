"""MinHash + LSH near-duplicate detection, implemented from scratch (stdlib).

Shingles -> k independent hashes -> signature; LSH bands group candidate
pairs. All seeded and deterministic.
"""

import hashlib

_MERSENNE = (1 << 61) - 1


def shingles(text: str, k: int = 5) -> set[int]:
    """Word 5-shingles hashed to ints."""
    words = text.lower().split()
    if len(words) < k:
        words = words + [""] * (k - len(words))  # short docs: one padded shingle
    out = set()
    for i in range(len(words) - k + 1):
        shingle = " ".join(words[i:i + k]).encode()
        out.add(int.from_bytes(hashlib.md5(shingle).digest()[:8], "big") % _MERSENNE)
    return out or {0}


def _hash_coeffs(num_hashes: int, seed: int):
    """Deterministic (a, b) pairs for h(x) = (a*x + b) mod p."""
    import random
    rng = random.Random(seed)
    return [(rng.randint(1, _MERSENNE - 1), rng.randint(0, _MERSENNE - 1))
            for _ in range(num_hashes)]


def minhash_signature(shingle_set: set[int], coeffs) -> list[int]:
    sig = []
    for a, b in coeffs:
        sig.append(min(((a * x + b) % _MERSENNE) for x in shingle_set))
    return sig


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def lsh_candidates(signatures: dict, bands: int = 20) -> set[tuple]:
    """signatures: doc_id -> signature list. Returns candidate pairs whose
    signatures agree in at least one band."""
    if bands < 1:
        raise ValueError("bands must be positive")
    if not signatures:
        return set()
    size = len(next(iter(signatures.values())))
    if size < bands or size % bands or any(len(s) != size for s in signatures.values()):
        raise ValueError("signatures must have equal length divisible by bands")
    rows = size // bands
    buckets: dict = {}
    for doc_id, sig in signatures.items():
        for band in range(bands):
            key = (band, tuple(sig[band * rows:(band + 1) * rows]))
            buckets.setdefault(key, []).append(doc_id)
    pairs = set()
    for ids in buckets.values():
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                pairs.add(tuple(sorted((ids[i], ids[j]))))
    return pairs
