"""Compare exact all-pairs Jaccard to LSH candidates on synthetic text."""

import argparse
import itertools
import json
import random
from pathlib import Path

from curate.minhash import _hash_coeffs, jaccard, lsh_candidates, minhash_signature, shingles


def corpus(seed=14):
    rng = random.Random(seed)
    word_list = '''bench lamp yard lantern trail gravel water basket meadow bicycle
    stone cabin river plank stream cloud clock kitchen plate glass brush linen window
    peach garden table chair pillow lemon hill bridge leaf timber brick garden stairs
    wheat bread chair frame fence wool coat button kettle path door tower garden patch
    pear orchard field creek barn book shelf paper desk carpet rope bucket railing
    rack hammer cloth pot shovel plate pepper bike post road gate vine root green'''.split()
    texts = []
    for _ in range(40):
        base = rng.choices(word_list, k=80)
        texts.append(" ".join(base))
        for count in (1, 2, 3, 4, 8):
            variant = base.copy()
            for idx in rng.sample(range(len(base)), count):
                variant[idx] = rng.choice(word_list)
            texts.append(" ".join(variant))
    return texts


def run():
    sets = [shingles(text) for text in corpus()]
    all_pairs = len(sets) * (len(sets) - 1) // 2
    reference = {(a, b) for a, b in itertools.combinations(range(len(sets)), 2)
                 if jaccard(sets[a], sets[b]) >= 0.75}
    coeffs = _hash_coeffs(60, 42)
    sigs = {i: minhash_signature(s, coeffs) for i, s in enumerate(sets)}
    result = {"documents": len(sets), "threshold": 0.75,
              "all_pairs": all_pairs, "reference_matches": len(reference), "variants": []}
    for bands in (10, 15, 20, 30):
        candidates = lsh_candidates(sigs, bands)
        found = candidates & reference
        result["variants"].append({"bands": bands, "candidates": len(candidates),
                                   "matches": len(found), "missed": len(reference - found),
                                   "recall": round(len(found) / len(reference), 4)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = Path(__file__).resolve().parent.parent / "results" / "ablation.json"
    actual = json.dumps(run(), indent=2) + "\n"
    if args.check:
        if actual != path.read_text():
            parser.exit(1, "Ablation results differ from the committed snapshot\n")
    else:
        path.write_text(actual)
    print(actual, end="")


if __name__ == "__main__":
    main()
