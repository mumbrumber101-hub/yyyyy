"""Keep original page numbers and reprint citations distinct."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_catalogue import DATA, PAGE
from build_citations import citation

ENTRIES = {item['id']: item for item in json.loads(DATA.search(PAGE.read_text())[2])}


class VerifiedSources(unittest.TestCase):
    def test_reprints(self):
        self.assertIn('49–52', ENTRIES['L239']['annotation'])
        self.assertIn('271–79.', citation(ENTRIES['L239'])['plain'])
        self.assertIn('216–43.', citation(ENTRIES['L047'])['plain'])
        self.assertIn('1–7.', ENTRIES['L044']['annotation'])
        self.assertIn('176–81.', citation(ENTRIES['L808'])['plain'])
        self.assertIn('162', ENTRIES['L808']['annotation'])

    def test_printed_pages(self):
        for key, pages in [('L1046','2479'), ('L1061','2479'), ('L915','38–44'),
                           ('L929','41–43, 47'), ('L947','12–16'), ('L955','20–24'),
                           ('L956','161–70')]:
            with self.subTest(key=key):
                self.assertTrue(citation(ENTRIES[key])['plain'].endswith(': ' + pages + '.'))
        self.assertIn('Five unnumbered pages.', citation(ENTRIES['L887'])['plain'])

    def test_forum_inserted_leaf(self):
        for key, pages, scan in [('L1044', '1–3', 18), ('L1009', '4–9', 22)]:
            data = citation(ENTRIES[key])
            self.assertTrue(data['url'].endswith('.pdf#page=' + str(scan)))
            self.assertTrue(data['plain'].endswith(': ' + pages + '.'))
            self.assertFalse(data['needsAccessDate'])

    def test_publication_dates_and_durations(self):
        for key, datestr, runtime in [('L901','December 8, 2022','44:54'),
                                     ('L598','February 8, 2024','11:48'),
                                     ('L599','September 7, 2023','9:08'),
                                     ('L1056','November 16, 2026','1:13:43'),
                                     ('L1057','November 16, 2026','1:16:53')]:
            data = citation(ENTRIES[key])
            self.assertIn(datestr, data['plain'])
            self.assertIn(runtime, data['plain'])
            self.assertFalse(data['needsAccessDate'])

    def test_separate_interview_versions(self):
        selection = citation(ENTRIES['L1092'])
        self.assertIn('Robert J. Whitaker.', selection['plain'])
        self.assertIn('6–18.', selection['plain'])
        self.assertTrue(selection['url'].endswith('.pdf#page=5'))
        self.assertIn('216–43.', citation(ENTRIES['L047'])['plain'])

    def test_adkins_letter_and_headnote(self):
        letter = citation(ENTRIES['L749'])
        self.assertTrue(letter['url'].endswith('.pdf#page=31'))
        self.assertIn('1973): 27–30.', letter['plain'])
        headnote = ENTRIES['L1007']
        self.assertIn('Berkley Medallion ed., September 1967, 211.', citation(headnote)['plain'])
        self.assertTrue(headnote['alternate'].endswith('.pdf#page=213'))

    def test_dannay_entry_and_review_pages(self):
        self.assertIn('265, under “Enfants Terribles.”', citation(ENTRIES['L883'])['plain'])
        self.assertIn('“Blood Off a Knife.”', ENTRIES['L883']['annotation'])
        for key, pages in [('L1038', '9.'), ('L1039', '6–7.')]:
            self.assertIn('Reviews,” ' + pages, citation(ENTRIES[key])['plain'])
            self.assertIn('Press, 1989.', citation(ENTRIES[key])['plain'])
            self.assertIn('1988', ' '.join(ENTRIES[key]['citationNotes']))

    def test_nolazine_ten(self):
        for key, page in [('L1093', '57'), ('L1094', '54'), ('L1095', '56')]:
            result = citation(ENTRIES[key])
            self.assertIn('no. 10 (1970), PDF p. ' + page, result['plain'])
            self.assertTrue(result['url'].endswith('#page=' + page))
