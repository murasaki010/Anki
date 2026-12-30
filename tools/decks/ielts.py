"""Build private study decks from the local EPUB and reviewed Cambridge OCR."""
import csv
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from . import DECKS_DIR as DECKS, ROOT


def cambridge():
    number = 0
    for line in (DECKS / 'cambridge.txt').read_text(encoding='utf8').splitlines():
        if line.startswith('# '):
            number += 1
            unit = f'剑桥进阶 · Unit {number:02} · {line[2:]}'
        elif line.strip():
            word, meaning = line.rsplit(' ', 1)
            yield word, meaning, unit
    assert number == 20


def text(node):
    return ' '.join(''.join(node.itertext()).split())


def red_book(path):
    with zipfile.ZipFile(path) as book:
        for n in range(1, 49):
            root = ET.fromstring(book.read(f'index_split_{n+5:03}.html'))
            unit = f'红宝书 · Word List {n:02}'
            entries = {}
            for p in root.findall('.//{*}p'):
                s = text(p)
                if not s or s.startswith('Word List'):
                    continue
                if '[' not in s and p.find('.//*[@class="calibre_7"]') is None:
                    continue
                # One pronunciation in this edition starts a separate paragraph.
                if s.startswith('[lɪ ˈdʒɪtɪmeɪt]'):
                    entries['legitimate'] += '；' + s
                    continue
                head = text(p[0]).split('[')[0].strip()
                word = head.rstrip('*').strip()
                meaning = s[len(head):].strip('* ')
                if word == 'standpoint t':
                    word = 'standpoint'
                meaning = {
                    'immune': '[ɪˈmjuːn] a. 免疫的；不受影响的',
                    'immigration': '[ˌɪmɪˈɡreɪʃn] n. 移民入境；移居',
                    'subtract': '[səbˈtrækt] vt. 减去；扣除',
                    'petroleum': '[pəˈtrəʊliəm] n. 石油',
                }.get(word, meaning)
                if word == 'compatriot':
                    meaning = meaning.replace('pætriət n.', 'pætriət] n.')
                # List 22 has a duplicated headword and shifted definitions.
                if word == 'glove' and '胶水' in meaning:
                    continue
                if n == 22:
                    meaning = {
                        'glove': '[glʌv] n. 手套', 'glue': '[gluː] n. 胶水；vt. 粘合',
                        'glutamate': '[ˈgluːtəmeɪt] n. 谷氨酸盐', 'goal': '[gəʊl] n. 目标；球门；进球',
                        'goggles': '[ˈgɒglz] n. 护目镜；泳镜', 'goodwill': '[ˌgʊdˈwɪl] n. 善意；信誉',
                        'gorge': '[gɔːdʒ] n. 峡谷；v. 狼吞虎咽',
                    }.get(word, meaning)
                meaning = re.sub(r'(?<=[\u4e00-\u9fff）)])(?=\[|(?:vt|vi|adj|adv|v|n|a)\.)', '；', meaning)
                assert word not in entries, (word, unit)
                entries[word] = meaning
            assert 50 <= len(entries) <= 100, unit
            for word, meaning in entries.items():
                yield word, meaning, unit


def export(name, cards):
    assert len({(w.casefold(), u) for w, m, u in cards}) == len(cards)
    for w, m, u in cards:
        assert re.search('[一-龥]', m) and re.search('[A-Za-z]', w), (w, m, u)
    with (DECKS / name).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, delimiter='\t', lineterminator='\n')
        writer.writerow(['word', 'meaning', 'unit'])
        writer.writerows(cards)
    print(name, len(cards), 'cards,', len({c[2] for c in cards}), 'units')


if __name__ == '__main__':
    epub = Path(sys.argv[1]) if len(sys.argv) > 1 else next((Path.home() / 'Downloads').glob('雅思词汇词根*加强版*epub'))
    c, r = list(cambridge()), list(red_book(epub))
    export('Cambridge-Advanced.tsv', c)
    export('红宝书.tsv', r)
    export('雅思双词书.tsv', c + r)
    # Rebuild the enriched web data with tools/enrich.py.
