"""Compile curated N2 lesson cards, retaining lesson-specific usage patterns."""
from collections import Counter

from . import DATA_DIR, write_book_json
from .japanese import POS, forms

BOOK = '新完全マスター語彙 N2'


def compile_deck():
    rows, counts, seen = [], Counter(), set()
    unit = None
    for line in (DATA_DIR / 'n2.txt').read_text(encoding='utf-8').splitlines():
        if line.startswith('# '):
            unit = BOOK + ' · ' + line[2:]
            continue
        word, reading, pos, meaning, *pairs, sentence = line.split()
        assert unit and (unit, word) not in seen and sentence.endswith(('。', '？')), line
        seen.add((unit, word))
        parts = pos.split('、')
        label = '／'.join(POS[p] for p in parts)
        patterns = [pair.split('=') for pair in pairs]
        assert len(patterns) >= 2 and all(len(p) == 2 and all(p) for p in patterns), line
        note = forms(word, parts)
        rows.append([word, meaning, unit, label, note, [[sentence, '']], reading, patterns])
        counts[unit] += 1
    for title, count in counts.items():
        print(title, count)
    print(len(rows), sum(len(r[7]) for r in rows))
    write_book_json('n2', BOOK, 'ja', rows)


if __name__ == '__main__':
    compile_deck()
