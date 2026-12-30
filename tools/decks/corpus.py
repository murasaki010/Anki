"""Collect IELTS EPUB notes/examples and Tatoeba sentence hits."""
import bz2
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from . import WORK_DIR
from .ielts import cambridge, red_book, text

BAD_SENTENCE_RE = re.compile(
    r'\b(fuck|rape|sex|suicide|kill|shit|murder|porn|naked|bitch|idiot|piss|damn|nazi|slut|racist|dick)\w*\b',
    re.I,
)


def rank_sentence(pair):
    s, credit = pair
    return (
        (15 if re.search(r'\b(Tom|Mary|John|Boston|Japan)\b', s) else 0)
        + abs(len(s) - 68) / 4
        + (0 if credit else -6)
    )


def load_ielts_corpus(epub_path: Path | None = None):
    epub = epub_path or next((Path.home() / 'Downloads').glob('雅思词汇*epub'))
    rows = list(cambridge()) + list(red_book(epub))
    words = {w.lower() for w, _m, _u in rows}
    notes = {}
    examples = defaultdict(list)
    with zipfile.ZipFile(epub) as z:
        for n in range(6, 54):
            w = None
            for p in ET.fromstring(z.read(f'index_split_{n:03}.html')).find('.//{*}body'):
                s = text(p)
                if p.tag.endswith('}p') and len(p) and ('[' in s or p.find('.//*[@class="calibre_7"]') is not None):
                    w = text(p[0]).split('[')[0].strip().rstrip('*').strip().lower()
                if w not in words:
                    continue
                if s.startswith('记 '):
                    notes[w] = s[2:]
                if s.startswith('例 '):
                    en = re.split('[一-龥]', s[2:])[0].strip()
                    if len(en) > 9 and en[-1] in '.?!':
                        examples[w].append([en, ''])
    print('notes', len(notes), 'examples', len(examples))

    forms = defaultdict(set)
    for w in words:
        forms[w].add(w)
        if ' ' in w:
            continue
        for x in [
            w + 's',
            w + 'ed',
            w + 'ing',
            w + 'es',
            w + 'd' if w.endswith('e') else '',
            w[:-1] + 'ing' if w.endswith('e') else '',
            w[:-1] + 'ies' if w.endswith('y') else '',
        ]:
            if x:
                forms[x].add(w)

    phrases = {w for w in words if ' ' in w}
    first = defaultdict(list)
    for w in phrases:
        first[w.split()[0]].append(w)

    cache = WORK_DIR / 'sentences.json'
    if not cache.exists():
        hits = defaultdict(list)
        with bz2.open(WORK_DIR / 'en.bz2', 'rt') as f:
            for line in f:
                i, _, s, author, *_ = line.strip().split('\t')
                if not 25 <= len(s) <= 128 or s[-1] not in '.?!' or author == '\\N' or not s[0].isupper():
                    continue
                low = s.lower()
                if BAD_SENTENCE_RE.search(low):
                    continue
                for token in set(re.findall('[a-z-]+', low)):
                    for w in forms.get(token, ()):
                        if len(hits[w]) < 100:
                            hits[w].append([s, i + ':' + author])
                    for w in first.get(token, ()):
                        if w in low:
                            hits[w].append([s, i + ':' + author])
        cache.write_text(json.dumps(hits))
    hits = json.loads(cache.read_text())
    return rows, words, notes, examples, forms, hits
