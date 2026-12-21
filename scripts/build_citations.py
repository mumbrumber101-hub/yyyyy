#!/usr/bin/env python3
"""Generate Chicago bibliography citations from the catalogue's recorded evidence.

Unknown dates, authors, editors, and publishers must never be supplied by guess.
The author registry and exceptional print sources are reviewed explicitly.
"""
import calendar
import html
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
AUTHORS = json.loads((ROOT / 'citation-authors.json').read_text())


def text(s):
    return html.unescape(re.sub('<[^>]+>', '', s))


def sentence(s):
    s = s.strip()
    if not s:
        return ''
    if s.endswith('”'):
        # A period closes the title inside both sets of quotation marks.
        # In a title like ‘Phoenic’’ only the last apostrophe is a closing quote.
        closing = '’”' if s.endswith('’”') and '‘' in s else '”'
        body = s[:-len(closing)]
        return body + ('' if text(body).endswith(('.', '?', '!', '…')) else '.') + closing
    return s + ('' if text(s).endswith(('.', '?', '!', '…')) else '.')


def date_value(raw):
    """Only convert dates explicitly identified by the record."""
    if re.match(r'(?i)about|approximately|undated|date not|exact |individual', raw):
        return ''
    if raw == '2025/2026':
        return ''
    raw = re.sub(r'^(Published|Online|Opened|Republished)\s+', '', raw, flags=re.I)
    if raw.startswith('Updated '):
        return 'Last modified ' + date_value(raw[8:])
    if raw.startswith('Last homepage revision '):
        return 'Last modified ' + raw[23:]
    m = re.fullmatch(r'(\d{4})[–-](\d{4})', raw)
    if m:
        return raw
    m = re.match(r'^(\d{4})-(\d{2})[–/](\d{2})', raw)
    if m:
        return f'{calendar.month_name[int(m[2])]}–{calendar.month_name[int(m[3])]} {m[1]}'
    m = re.match(r'^(\d{4})-(\d{2})-(\d{2}) to (\d{4})-(\d{2})-(\d{2})', raw)
    if m:
        if (m[1], m[2]) == (m[4], m[5]):
            return f'{calendar.month_name[int(m[2])]} {int(m[3])}–{int(m[6])}, {m[1]}'
        return date_value(raw.split(' to ')[0]) + '–' + date_value(raw.split(' to ')[1])
    m = re.match(r'^(\d{4})-(\d{2})-(\d{2})[–-](\d{2})(?!\d)', raw)
    if m:
        return f'{calendar.month_name[int(m[2])]} {int(m[3])}–{int(m[4])}, {m[1]}'
    m = re.match(r'^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?(?=$|[ ;,(])', raw)
    if m:
        year, month, day = m.groups()
        if month and day:
            return f'{calendar.month_name[int(month)]} {int(day)}, {year}'
        if month:
            return f'{calendar.month_name[int(month)]} {year}'
        if raw == '2022 autumn':
            return 'Autumn 2022'
        return year
    m = re.match(r'((?:January|February|March|April|May|June|July|August|September|October|November|December|Spring|Summer|Fall|Winter)(?:[–-](?:January|February|March|April|May|June|July|August|September|October|November|December))? \d{4})', raw)
    return m[1] if m else ''


def pages(value):
    def shorten(m):
        a, b = int(m[1]), int(m[2])
        if b <= a or a < 100 or a % 100 == 0 or len(str(a)) != len(str(b)):
            return m[0]
        if 1 <= a % 100 <= 9 and a // 100 == b // 100:
            return str(a) + '–' + str(b % 100)
        common = 0
        for x, y in zip(str(a), str(b)):
            if x != y:
                break
            common += 1
        return str(a) + '–' + str(b)[-max(2, len(str(b)) - common):]
    return re.sub(r'(\d+)[–-](\d+)', shorten, value)


INTERVIEWS = {
    'L020': ('Lafferty, R. A.', 'Darrell Schweitzer'),
    'L044': ('Lafferty, R. A.', 'Paul Walker'),
    'L047': ('Lafferty, R. A.', 'Robert Whitaker Sirignano'),
    'L089': ('Ellison, Harlan', 'Andrew Mass'),
    'L156': ('Pelan, John', 'John Owen'),
    'L190': ('Cheek, Kevin', 'Science Fiction Book Club participants'),
    'L239': ('Lafferty, R. A.', 'Tom Jackson'),
    'L334': ('Nat', 'Kevin Cheek'),
    'L359': ('Swanwick, Michael', 'Stephen Case'),
    'L644': ('Coleman, Sidney, and Gregory Benford', 'Paul C. Turner'),
    'L677': ('Evenson, Brian', 'Gauraa Shekhar'),
}

# These select the identified edition, not a mixture of original and reprint.
SOURCE_OVERRIDES = {
    'L725': ('<em>Maya</em>, no. 1 (Autumn 1970).', 'The essay occupies PDF pages 30–32; these are scan positions, not verified printed pagination. Exact publication day unverified.'),
    'L028': ('<em>THATTA ONLINE</em>, no. 458 (July 2026).', 'The catalogue also records the column number as 336.'),
    'L384': ('Ktistec Press, 2014–2020.', 'This entry covers volumes 1–5; editorial roles are not fully recorded.'),
    'L394': ('In <em>Uncanny Doubles: Doppelgängers, Twins, Clones and the Gothic</em>, edited by Simon Bacon, 233–50. Palgrave Macmillan, 2025.', 'The publisher’s suggested citation uses 2025. The chapter first appeared online on January 2, 2026.'),
    'L490': ('<em>Le Monde</em>, March 29, 2002.', 'The obituary appears on page 16.'),
    'L502': ('Arno Press, 1975.', 'This cites the published book. The original dissertation was submitted to East Texas State University in 1971.'),
    'L503': ('In <em>Clockwork Worlds: Mechanized Environments in SF</em>, edited by Richard D. Erlich and Thomas P. Dunn, 105–13. Greenwood Press, 1983.', 'The link describes the 2020 reprint. This citation gives the original chapter and its pagination.'),
    'L504': ('<em>The Journal of American Culture</em> 2, no. 2 (1979): 279–87.', 'This cites the original journal article, not its later reprints.'),
    'L505': ('Bloomsbury Academic, 2020.', 'The catalogue directs readers to chapter 3. This is a citation to the whole book.'),
    'L506': ('In <em>Imagining Apocalypse: Studies in Cultural Crisis</em>, edited by David Seed, 27–44. Palgrave Macmillan, 2000.', ''),
    'L507': ('In <em>Twentieth-Century American Science-Fiction Writers</em>, part 1 (A–L), edited by David Cowart and Thomas L. Wymer, 250–55. Vol. 8 of <em>Dictionary of Literary Biography</em>. Gale Research, 1981.', 'The link leads to a bibliographic record.'),
    'L508': ('In <em>Supernatural Fiction Writers: Fantasy and Horror</em>, edited by E. F. Bleiler, 1045–52. Charles Scribner’s Sons, 1985.', 'The link leads to a bibliographic record. Richard Bleiler edited the 2003 edition, in which the revised entry appears on pages 593–602.'),
    'L509': ('In <em>Survey of Science Fiction Literature</em>, edited by Frank N. Magill, 2:574–78. Salem Press, 1979.', 'The link is a bibliographic record, not the full entry.'),
    'L643': ('<em>The WSFA Journal</em>, January–February 2021, 3.', ''),
    'L644': ('<em>eI</em> 7, no. 1 (February 2008): 40–49.', 'The interview byline and the Science Fiction and Fantasy Research Database give Paul C. Turner. The contents give Paul T. Turner. The database supplies the reprint pagination. The original appeared in Vertex 1, no. 5 (December 1973), 34–37, 86–87.'),
    'L656': ('<em>Skiffy Thyme</em>, Spring 1980, 34.', ''),
    'L779': ('In <em>The Best of New Dimensions</em>, edited by Robert Silverberg, 103. Pocket Books, 1979.', ''),
    'L781': ('<em>Destinies</em> 1, no. 3 (April–June 1979): 184.', ''),
    'L783': ('In <em>Orbit 18</em>, edited by Damon Knight, 249–50. Harper &amp; Row, 1976.', ''),
}

VENUE_OVERRIDES = {
    'L258': '<em>SIGMA Review</em>', 'L366': 'Terry Bisson',
    'L423': 'Homo Magi', 'L455': 'WEB本の雑誌', 'L456': 'WEB本の雑誌',
    'L457': '<em>Мир фантастики</em>', 'L458': '<em>Мир фантастики</em>',
    'L513': '<em>Nemonymous Night</em>', 'L566': '<em>The Pickup</em>',
    'L606': '<em>The Colin McEnroe Show</em>. Connecticut Public',
    'L680': 'Conceptual Fiction', 'L690': 'Lost Books',
    'L760': 'Photograph of the contents page. Bolerium Books, via AbeBooks',
}


def citation(e):
    if e['author'] not in AUTHORS:
        raise ValueError(e['id'] + ': review this author in citation-authors.json')
    author = AUTHORS[e['author']]
    if 'citationSource' in e:
        # Preserve the exact edition, issue and page span of a reviewed citation.
        source = e['citationSource'].strip()
        if not source or re.search(r'<(?!/?em>).*?>', source) or source.count('<em>') != source.count('</em>'):
            raise ValueError(e['id'] + ': invalid citation source')
        lead = ' '.join(part for part in (sentence(html.escape(e.get('citationByline', author))),
                                          sentence(e['titleHtml']), sentence(source)) if part)
        notes = list(e.get('citationNotes', []))
        if e['titleKind'] == 'description':
            notes.append('The catalogue supplies a description in place of a formal title.')
        if not author:
            notes.append('The citation begins with the title because the source has no single verified byline.')
        return {'html': lead, 'plain': text(lead), 'url': e['url'],
                'needsAccessDate': e.get('needsAccessDate', bool(e['url']) and not date_value(e['date'])),
                'notes': notes}
    title = e['titleHtml']
    date = date_value(e['date'])
    venue = VENUE_OVERRIDES.get(e['id'], e['venueHtml'])
    notes = []
    if (e['id'] not in ('L394', 'L644') and date != e['date']
            and not re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2}|[–/]\d{2})?)?|Undated', e['date'])):
        notes.append(sentence(e['date']))
    if e['titleKind'] == 'description':
        notes.append('The catalogue supplies a description in place of a formal title.')
    attribution = ''
    if e['id'] in INTERVIEWS:
        author, interviewer = INTERVIEWS[e['id']]
        attribution = 'Interview by ' + html.escape(interviewer) + '.'
    elif '; translated by ' in e['author']:
        attribution = 'Translated by ' + html.escape(e['author'].split('; translated by ')[1]) + '.'
    elif e['id'] == 'L543':
        attribution = 'Translated by Karl Pov [Charles Power].'
    elif e['id'] in ('L555', 'L556'):
        attribution = 'Created by ' + html.escape(e['author'].removeprefix('creator credited through ')) + '.'
    if not author and not attribution:
        notes.append('The citation begins with the title because the source has no single verified byline.')
    if e['id'] == 'L760':
        notes.append('Bolerium Books dates the issue to 1980 and lists Richard Dorsett as editor. The listing itself is undated.')
    if e['id'] == 'L401':
        title = '“Mapping Planet Auschwitz: Non-Mimetic Writing and the Holocaust in Anglo-American Fiction”'
        notes.append('The catalogue directs readers to section 2.2; the thesis date is 2016, not the 2017 repository date.')
    source = ''
    needs_access = False
    # The linked PDFs are the reprinted issues, with issue-specific pagination.
    fol = re.search(r'<em>Feast of Laughter</em> (\d), pp\. ([\d–-]+)', venue)
    if fol and 'drive.google.com/' in e['url']:
        year = {'1': '2014', '2': '2015', '3': '2015', '4': '2017', '5': '2020'}[fol[1]]
        source = f'<em>Feast of Laughter</em>, no. {fol[1]} ({year}): {pages(fol[2])}.'
        if 'reprint' in e['date'].lower() or not e['date'].startswith(year):
            notes.append('This cites the linked Feast of Laughter edition and its page range.')
    elif e['id'] == 'L761':
        # The program year is already in the venue. The linked reprint is undated.
        source = sentence(venue)
        notes.append('The original program dates to 1987. The web reprint is undated.')
        needs_access = True
    elif e['id'] in SOURCE_OVERRIDES:
        source, note = SOURCE_OVERRIDES[e['id']]
        if note:
            notes.append(note)
    elif re.search(r'(MA|PhD|DPhil) (?:thesis|dissertation)', venue):
        m = re.match(r'(.*?) (MA|PhD|DPhil) (?:thesis|dissertation)', venue)
        degree = 'Master’s thesis' if m[2] == 'MA' else 'PhD diss.' if m[2] == 'PhD' else 'DPhil thesis'
        source = f'{degree}, {m[1]}, {date or "n.d."}.'
    else:
        periodical = re.match(r'^(<em>[^<]+</em>)\s+(\d+(?:[–/-]\d+)*)(?:\.(\d+(?:[–-]\d+)*)|\((\d+(?:[–-]\d+)*)\))?(?=$|[,; ])', venue)
        if periodical:
            container, number, issue1, issue2 = periodical.groups()
            issue = issue1 or issue2
            source = container + (f' {number}, no. {issue}' if issue else f', no. {number}')
            source += f' ({html.escape(date or "n.d.")})'
            needs_access = not date
            page = re.search(r'\bpp?\.\s*([\d–-]+)', venue)
            source += (': ' + pages(page[1]) if page else '') + '.'
        else:
            source = venue
            if date.startswith('Last modified '):
                source = sentence(source) + ' ' + html.escape(date)
            elif date:
                source += ', ' + html.escape(date)
            needs_access = not bool(date)
            source = sentence(source)
    lead = ' '.join(s for s in [sentence(html.escape(author)), sentence(title), attribution, source] if s)
    return {'html': lead, 'plain': text(lead), 'url': e['url'],
            'needsAccessDate': needs_access, 'notes': notes}


def build(records):
    data = {e['id']: citation(e) for e in records}
    serialized = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return '/* Generated by scripts/build_catalogue.py. Do not edit by hand. */\nwindow.CATALOGUE_CITATIONS=' + serialized + ';\n'


if __name__ == '__main__':
    from build_catalogue import DATA, PAGE
    records = json.loads(DATA.search(PAGE.read_text())[2])
    (ROOT / 'citations-data.js').write_text(build(records))
    print(f'Built {len(records)} Chicago bibliography citations.')
