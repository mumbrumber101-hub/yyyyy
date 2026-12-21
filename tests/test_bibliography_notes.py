import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_catalogue import DATA, PAGE, note_links, row
from build_citations import citation

CAT = {e['id']: e for e in json.loads(DATA.search(PAGE.read_text())[2])}

class AnnotatedSources(unittest.TestCase):
    def test_print_record_has_an_essay_link_but_no_fictitious_source(self):
        for key in ['L803', 'L1086', 'L1087']:
            entry = CAT[key]
            html = row(entry, entry['annotationHtml'], entry['url'])
            self.assertIn('class="cited-in"', html)
            self.assertNotIn('href=""', html)
            self.assertNotIn('class="title" href', html)
            self.assertFalse(citation(entry)['needsAccessDate'])
            self.assertFalse(citation(entry)['url'])
            self.assertIn('Unpublished manuscript', citation(entry)['plain'])

    def test_article_citations(self):
        self.assertIn('7, no. 2 (March 1982): 73–81.', citation(CAT['L790'])['plain'])
        self.assertIn('40, no. 11 (2026): 1705–25.', citation(CAT['L396'])['plain'])
        self.assertIn('August 28, 2025', CAT['L396']['annotation'])
        self.assertIn('1997', CAT['L022']['annotation'])
        self.assertIn('(2015): 105–14.', citation(CAT['L022'])['plain'])
        self.assertIn('Interview by Ron Wolfe.', citation(CAT['L792'])['plain'])

    def test_delap_surveys_keep_distinct_pages(self):
        self.assertIn('9–16.', citation(CAT['L610'])['plain'])
        self.assertIn('17–25.', citation(CAT['L802'])['plain'])
        self.assertNotIn('Days of Grass', CAT['L610']['annotation'])
        self.assertIn('Days of Grass', CAT['L802']['annotation'])

    def test_undated_web_item_and_untrusted_note(self):
        self.assertTrue(citation(CAT['L982'])['needsAccessDate'])
        with self.assertRaisesRegex(ValueError, 'invalid blog reference'):
            note_links(dict(CAT['L790'], citedIn=[{'url':'https://example.org/', 'label':'test'}]))
