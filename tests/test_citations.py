import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_catalogue import DATA, PAGE
from build_citations import AUTHORS, citation, date_value, pages, sentence

RECORDS = {r['id']: r for r in json.loads(DATA.search(PAGE.read_text())[2])}


class CitationTests(unittest.TestCase):
    def test_uncertain_dates_are_not_invented(self):
        for raw in ['Undated', 'Approximately 2026-09-26; displayed 6d ago', '2025/2026', 'Exact date not exposed']:
            self.assertEqual(date_value(raw), '')
        self.assertEqual(date_value('2026-01-31 to 2026-02-01'), 'January 31, 2026–February 1, 2026')
        self.assertEqual(date_value('2002-07-16 to 2002-07-27'), 'July 16–27, 2002')
        self.assertEqual(date_value('1969-02/03'), 'February–March 1969')
        self.assertEqual(date_value('1972-04–05'), 'April–May 1972')
        self.assertEqual(date_value('1972-04-05'), 'April 5, 1972')

    def test_reprint_keeps_one_edition(self):
        result = citation(RECORDS['L020'])
        self.assertIn('no. 4 (2017): 204–15.', result['plain'])
        self.assertNotIn('1982', result['plain'])
        self.assertTrue(result['plain'].startswith('Lafferty, R. A.'))
        self.assertIn('Interview by Darrell Schweitzer.', result['plain'])

    def test_program_year_does_not_date_web_reprint(self):
        result = citation(RECORDS['L761'])
        for field in ('plain', 'html'):
            self.assertEqual(result[field].count('1987'), 1)
            self.assertIn('1987 OKon program. Web reprint by Oklahoma Science Fiction Writers.', result[field])
        self.assertTrue(result['needsAccessDate'])
        self.assertTrue(any('web reprint is undated' in note for note in result['notes']))

    def test_stories_in_unquoted_descriptions(self):
        for identity, story in {
            'L768': 'Narrow Valley',
            'L778': 'Snuffles',
            'L780': 'St. Poleander’s Eve',
            'L785': 'The Cliff Climbers',
        }.items():
            with self.subTest(identity=identity):
                record = RECORDS[identity]
                self.assertEqual(record['titleKind'], 'description')
                self.assertTrue(record['title'].endswith(f'“{story}”'))
                result = citation(record)
                for field in ('plain', 'html'):
                    self.assertIn(f'“{story}.” ', result[field])

    def test_dates_and_known_source_types(self):
        self.assertTrue(citation(RECORDS['L079'])['needsAccessDate'])
        self.assertFalse(citation(RECORDS['L001'])['needsAccessDate'])
        self.assertIn('PhD diss., University of Liverpool, 2016.', citation(RECORDS['L401'])['plain'])
        self.assertIn('Arno Press, 1975.', citation(RECORDS['L502'])['plain'])

    def test_chapter_and_online_dates_stay_distinct(self):
        result = citation(RECORDS['L394'])
        self.assertIn('In <em>Uncanny Doubles:', result['html'])
        self.assertIn('edited by Simon Bacon, 233–50. Palgrave Macmillan, 2025.', result['plain'])
        self.assertNotIn('2026', result['plain'])
        self.assertTrue(any('January 2, 2026' in n for n in result['notes']))
        self.assertFalse(result['needsAccessDate'])

    def test_original_editions_and_reprints(self):
        for identity, credit in {
            'L503': 'Richard D. Erlich and Thomas P. Dunn, 105–13. Greenwood Press, 1983.',
            'L507': 'David Cowart and Thomas L. Wymer, 250–55.',
            'L508': 'E. F. Bleiler, 1045–52. Charles Scribner’s Sons, 1985.',
            'L644': 'Interview by Paul C. Turner. eI 7, no. 1 (February 2008): 40–49.',
            'L783': 'In Orbit 18, edited by Damon Knight, 249–50. Harper & Row, 1976.',
        }.items():
            self.assertIn(credit, citation(RECORDS[identity])['plain'])
        self.assertTrue(citation(RECORDS['L644'])['plain'].startswith('Coleman, Sidney, and Gregory Benford.'))
        self.assertNotIn('1973', citation(RECORDS['L644'])['plain'])
        self.assertNotIn('2003', citation(RECORDS['L508'])['plain'])

    def test_incomplete_sources_are_flagged(self):
        self.assertTrue(citation(dict(RECORDS['L486'], date='Undated'))['needsAccessDate'])
        self.assertTrue(citation(RECORDS['L760'])['needsAccessDate'])
        self.assertIn('Translated by Karl Pov [Charles Power].', citation(RECORDS['L543'])['plain'])
        self.assertTrue(citation(RECORDS['L390'])['plain'].startswith('Science Fiction,'))
        unknown = dict(RECORDS['L001'], author='Future Unreviewed Author')
        with self.assertRaisesRegex(ValueError, 'review this author'):
            citation(unknown)

    def test_punctuation_and_pages(self):
        self.assertEqual(sentence('“A Title”'), '“A Title.”')
        self.assertEqual(sentence('“A Question?”'), '“A Question?”')
        self.assertEqual(sentence('“On ‘Snuffles’”'), '“On ‘Snuffles.’”')
        self.assertEqual(sentence('“On ‘Really?’”'), '“On ‘Really?’”')
        self.assertEqual(sentence('“69. ‘Phoenic’’”'), '“69. ‘Phoenic’.’”')
        self.assertEqual(sentence('<em>A Book</em>'), '<em>A Book</em>.')
        for start, end in [('204–215', '204–15'), ('101–109', '101–9'), ('100–104', '100–104'), ('107–110', '107–10'), ('1087–1089', '1087–89')]:
            self.assertEqual(pages(start), end)

    def test_every_record_preserves_source_link(self):
        for record in RECORDS.values():
            result = citation(record)
            self.assertEqual(result['url'], record['url'])
            self.assertNotIn('<em>', result['plain'])
            self.assertNotIn('</em>', result['plain'])
            self.assertNotIn('’.”', result['plain'])
            self.assertNotIn(', Last modified', result['plain'])
            self.assertTrue(result['plain'])


if __name__ == '__main__':
    unittest.main()
