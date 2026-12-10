import unittest

from curate.filters import exact_hash, guess_language, pii_hits, quality_issues
from curate.minhash import _hash_coeffs, jaccard, lsh_candidates, minhash_signature, shingles
from curate.pipeline import curate


TEXT = ('The river crossed the quiet valley and flowed beneath the old stone bridge. '
        'At night the lamps reflected off the water with a soft glow. '
        'In the morning the village opened its market on the sunny bank.')


def row(key, text):
    return {"id": key, "text": text}


class FilteringTests(unittest.TestCase):
    def test_language(self):
        self.assertEqual(guess_language(TEXT), 'en')
        self.assertEqual(guess_language('La porta della casa e il tetto sono nuovi.'), 'it')
        self.assertEqual(guess_language('الكتاب على الطاولة'), 'ar')
        self.assertEqual(guess_language('XYZzy'), 'other')

    def test_email_marker(self):
        self.assertEqual(pii_hits('Contact reader@example.com for details'), ['email'])

    def test_quality_finds_repeated_lines(self):
        self.assertIn('boilerplate_lines', quality_issues('This is one repeated line\n' * 6))

    def test_empty_and_no_match(self):
        self.assertEqual(lsh_candidates({}, bands=20), set())
        self.assertEqual(curate([])[2]['rows'], 0)
        self.assertEqual(jaccard(shingles('red'), shingles('blue')), 0)

    def test_signature_seeded_and_identical(self):
        left = minhash_signature(shingles(TEXT), _hash_coeffs(60, 42))
        self.assertEqual(left, minhash_signature(shingles(TEXT), _hash_coeffs(60, 42)))
        self.assertEqual(lsh_candidates({'a': left, 'b': left}, 20), {('a', 'b')})

    def test_preserves_first_and_audits_filters(self):
        kept, audit, counts = curate([row('base', TEXT), row('copy', TEXT.upper()),
            row('near', TEXT + ' Then it rained.'), row('short', 'The clouds.'),
            row('other', 'xyzzy'), row('pii', TEXT + ' reader@example.com')])
        self.assertEqual([r['id'] for r in kept], ['base'])
        self.assertEqual([r['status'] for r in audit], ['kept', 'exact_duplicate',
            'near_duplicate', 'quality', 'language', 'pii_pattern'])
        self.assertEqual(audit[2]['matched_id'], 'base')
        self.assertFalse(any('text' in event for event in audit))
        self.assertEqual(counts['rows'], 6)
        self.assertEqual(exact_hash(TEXT.upper()), exact_hash(TEXT))

    def test_invalid_ids_and_bands(self):
        with self.assertRaises(ValueError):
            curate([row('a', TEXT), row('a', TEXT)])
        with self.assertRaises(ValueError):
            curate([row('a', TEXT)], bands=7)
        with self.assertRaises(ValueError):
            curate([row('a', [])])
        with self.assertRaises(ValueError):
            lsh_candidates({'a': [1, 2], 'b': [1]}, bands=2)


if __name__ == '__main__':
    unittest.main()
