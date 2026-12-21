#!/usr/bin/env python3
"""Build and validate the About catalogue's reviewed Chicago-style markup.

Edit the embedded JSON in bibliography/index.html, then run this file. --check validates
without writing. The source strings remain available for search and CSV.
This deliberately does not guess whether an ambiguous title names a story,
collection, character, website, or series; that is an editorial decision.
"""
import argparse
import collections
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / 'bibliography' / 'index.html'
DATA = re.compile(r'(<script id="data"[^>]*>)(.*?)(</script>)', re.S)
TABLE = re.compile(r'(<tbody id="entries">)(.*?)(</tbody>)', re.S)


class Fragment(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag != 'em' or attrs:
            raise ValueError('Rich fields allow only <em> with no attributes')
        if self.stack:
            raise ValueError('Nested emphasis is not allowed')
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise ValueError('Unbalanced rich-text markup')

    def handle_data(self, text):
        self.text.append(text)


def words(s):
    return ''.join(c for c in s.casefold() if c.isalnum())


def validate(records):
    seen = set()
    for e in records:
        identity = e.get('id', '<missing ID>')
        if not re.fullmatch(r'L\d+', identity) or identity in seen:
            raise ValueError(f'Invalid or duplicate ID: {identity}')
        seen.add(identity)
        if not e.get('sortAuthor', '').strip():
            raise ValueError(f'{identity}: author filing key required')
        if e.get('titleKind') not in ('short', 'book', 'description'):
            raise ValueError(f'{identity}: choose titleKind before publishing')
        for key in ('title', 'venue', 'annotation'):
            rich = e.get(key + 'Html')
            if not isinstance(rich, str) or not rich:
                raise ValueError(f'{identity}: {key}Html needs editorial review')
            parser = Fragment()
            parser.feed(rich)
            parser.close()
            if parser.stack:
                raise ValueError(f'{identity}: unclosed emphasis in {key}')
            if words(''.join(parser.text)) != words(e[key]):
                raise ValueError(f'{identity}: {key}Html differs from its source words')
            if any(t in rich for t in ('““', '””', '‘‘', '<em></em>')):
                raise ValueError(f'{identity}: duplicated delimiters in {key}')
        if e['titleKind'] == 'short' and not (e['titleHtml'].startswith('“') and e['titleHtml'].endswith('”')):
            raise ValueError(f'{identity}: a short-work title needs outer quotation marks')
        if e['titleKind'] == 'book' and '<em>' not in e['titleHtml']:
            raise ValueError(f'{identity}: a book title needs italics')
        for key in ('url', 'alternate'):
            if e.get(key) and not re.match(r'^https?://', e[key]):
                raise ValueError(f'{identity}: invalid {key}')


def catalogue_links(records):
    """Keep editorial links separate from the transcribed source fields."""
    settings = json.loads((ROOT / 'catalogue-links.json').read_text())
    by_id = {record['id']: record for record in records}
    spans = collections.defaultdict(list)
    for ref in settings['references']:
        label = re.escape(html.escape(ref['label'], quote=False))
        patterns = {'italic': rf'<em>({label})</em>',
                    'quoted': rf'“({label})(?=[.,]?”)',
                    'text': rf'({label})'}
        url = ref['url']
        if not url.startswith('https://'):
            raise ValueError(f'Invalid reference URL: {url}')
        for identity in ref['entries']:
            annotation = by_id[identity]['annotationHtml']
            match = re.search(patterns[ref['form']], annotation)
            if not match:
                raise ValueError(f'{identity}: review link for {ref["label"]!r}')
            start, end = match.span(1)
            spans[identity].append((start, end, url))
    annotations = {}
    for identity, links in spans.items():
        annotation = by_id[identity]['annotationHtml']
        boundary = len(annotation)
        for start, end, url in sorted(links, reverse=True):
            if end > boundary:
                raise ValueError(f'{identity}: overlapping links')
            label = annotation[start:end]
            anchor = (f'<a href="{html.escape(url, quote=True)}" target="_blank" '
                      f'rel="noopener">{label}</a>')
            annotation = annotation[:start] + anchor + annotation[end:]
            boundary = start
        annotations[identity] = annotation
    source_urls = {}
    for identity, page in settings['pdfPages'].items():
        url = by_id[identity]['url']
        if not isinstance(page, int) or page < 1 or '.pdf' not in url.lower() or '#' in url:
            raise ValueError(f'{identity}: review PDF page {page}')
        source_urls[identity] = f'{url}#page={page}'
    return annotations, source_urls


def note_links(record):
    """Link to the citing essay separately from the item being described."""
    links = []
    for note in record.get('citedIn', []):
        if not re.fullmatch(r'https://www\.arriveateasterwine\.com/post/[^\s?#]+#viewer-[\w%-]+', note['url']):
            raise ValueError(f'{record["id"]}: invalid blog reference')
        label = html.escape(note['label'], quote=False)
        for work in note.get('italic', []):
            term = html.escape(work, quote=False)
            if not term or term not in label:
                raise ValueError(f'{record["id"]}: review note title')
            label = label.replace(term, '<em>' + term + '</em>')
        href = html.escape(note['url'], quote=True)
        links.append(f'<a href="{href}" target="_blank" rel="noopener">{label}</a>')
    if not record.get('url') and not links:
        raise ValueError(f'{record["id"]}: missing source or note')
    return ''.join(f'<p class="cited-in">Cited in {link}</p>' for link in links)


def row(e, annotation, source_url):
    esc = html.escape
    identity = esc(e["id"])
    alternate = ('<p><a class="alternate-source" href="' + esc(e['alternate'], quote=True) +
                 '" target="_blank" rel="noopener">' +
                 esc(e.get('alternateLabel', 'Alternate source')) + '</a></p>') if e.get('alternate') and e.get('alternateVisible', True) else ''
    annotation_link = alternate if e.get('alternatePlacement') == 'annotation' else ''
    source_link = '' if annotation_link else alternate
    quoted = e['titleKind'] == 'short'
    title = e['titleHtml'][1:-1] if quoted else e['titleHtml']
    title_link = (f'<a class="title" href="{esc(source_url, quote=True)}" '
                  f'target="_blank" rel="noopener">{title}</a>')
    if not source_url:
        title_link = f'<span class="title print-title">{title}</span>'
    title_line = (f'<span class="title entry-title quoted-title">“{title_link}”</span>' if quoted
                  else f'<span class="title entry-title">{title_link}</span>')
    return (f'<tr id="{esc(e["id"])}" data-id="{esc(e["id"])}">'
            f'<td class="who"><a class="entry-id" href="#{identity}" aria-label="Link to entry {identity}">{identity}</a>'
            f'<strong>{esc(e["author"])}</strong><span>{esc(e["date"])}</span>'
            f'<span class="language">{esc(e["language"])}</span></td>'
            f'<td class="what">{title_line}'
            f'<span class="venue">{e["venueHtml"]}</span>'
            f'<span class="subject">{esc(e["category"])}</span>{source_link}</td>'
            f'<td class="annotation">{annotation}{annotation_link}{note_links(e)}</td>'
            f'<td class="status"><span class="priority">{esc(e["priority"])}</span></td></tr>')


def build(source):
    match = DATA.search(source)
    if not match:
        raise ValueError('Missing catalogue data')
    records = json.loads(match[2])
    validate(records)
    totals = collections.Counter(e['section'] for e in records)
    annotations, source_urls = catalogue_links(records)
    replacement = ''.join(row(e, annotations.get(e['id'], e['annotationHtml']),
                              source_urls.get(e['id'], e['url'])) for e in records)
    output, n = TABLE.subn(lambda m: m[1] + replacement + m[3], source)
    if n != 1:
        raise ValueError('Expected exactly one catalogue table')
    for field in ('category', 'language'):
        choices = sorted({r[field] for r in records}, key=str.casefold)
        options = ''.join(f'<option value="{html.escape(v)}">{html.escape(v)}</option>' for v in choices)
        output, hits = re.subn(r'(<select id="' + field + r'"><option value="">[^<]*</option>).*?(</select>)',
                               lambda m: m[1] + options + m[2], output)
        if hits != 1:
            raise ValueError('Missing filter: ' + field)
    labels = {'selected': f'Criticism and resources ({totals["Criticism and resources"]})',
              'posts': f'Posts and conversations ({totals["Posts and conversations"]})',
              'all': f'Everything ({len(records):,})'}
    for value, label in labels.items():
        output = re.sub(r'(<option value="' + value + r'">)[^<]*(</option>)',
                        lambda m: m[1] + label + m[2], output)
    output = re.sub(r'(<span class="count" id="count"[^>]*>)[\d,]+ entries',
                    lambda m: m[1] + f'{len(records):,} entries', output)
    output = re.sub(r'JavaScript is disabled\. All [\d,]+ entries',
                    f'JavaScript is disabled. All {len(records):,} entries', output)
    return output, records


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--check', action='store_true')
    opts = args.parse_args()
    original = PAGE.read_text()
    result, records = build(original)
    about = ROOT / 'index.html'
    about_result, sections = re.subn(r'(<span id="total">)[\d,]+(</span>)',
                                     lambda m: m[1] + f'{len(records):,}' + m[2], about.read_text())
    if sections != 1 or opts.check and about_result != about.read_text():
        raise SystemExit('Check the bibliography count on About.')
    from build_citations import build as build_citations
    citation_path = ROOT / 'citations-data.js'
    citation_output = build_citations(records)
    if opts.check and result != original:
        raise SystemExit('Static rows or counts are stale. Run scripts/build_catalogue.py.')
    if opts.check and (not citation_path.exists() or citation_path.read_text() != citation_output):
        raise SystemExit('Citations are stale. Run scripts/build_catalogue.py.')
    if not opts.check:
        PAGE.write_text(result)
        about.write_text(about_result)
        citation_path.write_text(citation_output)
    print(f'Validated {len(records)} records: reviewed markup, source words, links, rows, and counts.')
