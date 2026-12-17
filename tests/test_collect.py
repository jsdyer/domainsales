import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from collect import FIELDS, PERIODS, PLACEMENTS, extension_rows, keyword_rows, publish, read_rows
from sales_checks import check_extension, check_values, read_object, validate_capture


def row(name, figures, groups=PERIODS):
    item = {'extension' if groups == PERIODS else 'keyword': name}
    for group in groups:
        for key, value in zip(FIELDS, figures.get(group, [0] * 5), strict=True):
            item[group + '_' + key] = str(value)
    return item


class AggregateTests(unittest.TestCase):
    def setUp(self):
        # The two formats of the .bot key carry different nonempty groups.
        all_sales = [2, 250, 400, 500, 150]
        self.main = row('.bot', {'all': all_sales, 'all_wholesale': [1, 100, 100, 100, 0]})
        self.other = row(' .BOT\t', {'all_retail': [1, 400, 400, 400, 0], '5y': all_sales})
        self.compound = row('.in.com ', {'all': [1, 2000, 2000, 2000, 0],
                                         'all_retail': [1, 2000, 2000, 2000, 0]})

    def test_disjoint_padded_records_combine_in_either_order(self):
        result = extension_rows([self.other, self.main, self.compound])
        self.assertEqual(result, extension_rows([self.main, self.compound, self.other]))
        self.assertEqual(set(result), {'.bot', '.in.com'})
        self.assertEqual(result['.bot'], {'all': [2, 250, 400], 'all_retail': [1, 400, 400],
                                         'all_wholesale': [1, 100, 100], '5y': [2, 250, 400]})

    def test_overlapping_and_contradictory_rows_are_never_summed_or_overwritten(self):
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            extension_rows([self.main, self.other, dict(self.other, extension='.bot')])
        with self.assertRaisesRegex(ValueError, 'reconcile'):
            extension_rows([self.main])
        with self.assertRaisesRegex(ValueError, 'windows'):
            check_extension('.bot', {'all': [2, 250, 400], 'all_retail': [2, 250, 400],
                                     '3y': [1, 300, 300]})

    def test_zero_count_cannot_discard_money_or_nonfinite_figures(self):
        for value in ('250', 'nan', 'inf'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                extension_rows([dict(self.compound, all_wholesale_price_avg=value)])
        for values in ([1, 200, 200, 200, 1], [2, 120, 200, 240, 80], [True, 100, 100, 100, 0]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                check_values(values, retail=True, full=True)

    def test_keywords_preserve_non_ascii_spellings_and_reject_collisions(self):
        source = row(' Küche ', {'exact': [1, 200, 200, 200, 0]}, PLACEMENTS)
        self.assertEqual(keyword_rows([source]), {'k': {'küche': {'exact': [1, 200, 200, 200, 0]}}})
        with self.assertRaisesRegex(ValueError, 'Duplicate keyword'):
            keyword_rows([source, dict(source, keyword='küche')])
        with self.assertRaisesRegex(ValueError, 'key'):
            keyword_rows([dict(source, keyword=' ')])

    def test_files_reject_truncation_and_duplicate_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'data.csv'
            for text in ['a,b\n1\n', 'a,a\n1,2\n', 'a,b\n1,2,3\n']:
                path.write_text(text)
                with self.assertRaises(ValueError):
                    list(read_rows(path, 'test'))
            path.write_text('a,b\n1,2\n')
            with patch('collect.LIMIT', 5), self.assertRaisesRegex(ValueError, 'limit'):
                list(read_rows(path, 'test'))
            path.write_text('{"a":1,"a":2}')
            with self.assertRaisesRegex(ValueError, 'Duplicate JSON'):
                read_object(path)


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.data = Path(temporary.name) / 'data'
        self.ext = {key: {'all': [1, 500, 500], 'all_retail': [1, 500, 500]}
                    for key in ['.ca', '.com'] + [f'.t{x}' for x in range(100)]}
        self.keywords = {'a': {f'a{i}': {'start': [1, 200, 200, 200, 0]} for i in range(1000)}}
        publish(self.data, self.ext, self.keywords, '2026-12-06')

    def test_shuffled_keyword_detected_before_replacing_original_edition(self):
        keywords = self.keywords['a']
        keywords['b42'] = keywords.pop('a42')
        with self.assertRaisesRegex(ValueError, 'Misplaced'):
            publish(self.data, self.ext, self.keywords, '2026-12-15')
        validate_capture(self.data)
        self.assertEqual(json.loads((self.data / 'index.json').read_text())['retrieved'], '2026-12-06')

    def test_publication_never_removes_unrelated_files(self):
        evidence = self.data / 'notes.txt'
        evidence.write_text('keep')
        with self.assertRaisesRegex(ValueError, 'Unexpected file'):
            publish(self.data, self.ext, self.keywords, '2026-12-15')
        self.assertEqual(evidence.read_text(), 'keep')

    def test_stale_shard_and_incorrect_counts_cannot_pass_build_validation(self):
        stale = self.data / 'keywords/b.json'
        stale.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'Keyword files'):
            validate_capture(self.data)
        publish(self.data, self.ext, self.keywords, '2026-12-12')
        self.assertFalse(stale.exists())
        index = self.data / 'index.json'
        index.write_text(json.dumps({**read_object(index), 'keywords': 1001}))
        with self.assertRaisesRegex(ValueError, 'Keyword count'):
            validate_capture(self.data)

    def test_old_and_invalid_fingerprint_replays_leave_current_edition_untouched(self):
        with self.assertRaisesRegex(ValueError, "newer"):
            publish(self.data, self.ext, self.keywords, '2026-12-05')
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            publish(self.data, self.ext, self.keywords, '2026-12-07', extension_sha256='bad')
        self.assertEqual(read_object(self.data / 'index.json')['retrieved'], '2026-12-06')

    def test_replay_requires_both_files_and_original_date(self):
        import collect
        from hashlib import sha256
        from contextlib import redirect_stderr
        import io
        with patch.object(collect, 'urlopen', side_effect=AssertionError("unexpected download")):
            for args in [['--extensions', 'x'], ['--keywords', 'k', '--extensions', 'x'],
                         ['--keywords', 'k', '--extensions', 'x', '--as-of', '2999-01-01']]:
                with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                    collect.main(args)
            csv = self.data.parent / 'test.csv'
            original = b'extension,number\r\n.ca,42\r\n'
            csv.write_bytes(original)
            with patch.object(collect, "ROOT", self.data.parent), \
                    patch.object(collect, 'extension_rows', side_effect=lambda rows: list(rows)), \
                    patch.object(collect, 'keyword_rows', side_effect=lambda rows: list(rows)), \
                    patch.object(collect, 'publish') as publish_mock:
                collect.main(['--keywords', str(csv), '--extensions', str(csv), '--as-of', '2021-09-15'])
                self.assertEqual(publish_mock.call_args.args[3], '2021-09-15')
                self.assertEqual(publish_mock.call_args.kwargs['extension_sha256'], sha256(original).hexdigest())
