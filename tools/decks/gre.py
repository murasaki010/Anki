"""Build the GRE deck (GRE词汇逆序记忆小词典 + 数学词汇附录 -> site/decks/gre.js).

Mnemonic = strict root analysis (tools.roots.segment, validated against Wiktionary etymology),
falling back to the 雅思 book's own 词根记忆 notes; never 联想/发音/语境 tricks.
Examples come from the 雅思 EPUB and Tatoeba (CC-BY 2.0 UK). Never copy work/ or decks/.
"""
import bz2
import json
import re
from collections import Counter, defaultdict

from tools.roots import build_gre_inflections
from . import GRE_WORK, WORK_DIR, gre_clean as clean, write_book_json
from .corpus import BAD_SENTENCE_RE, rank_sentence


def load(name):
    return json.loads((GRE_WORK / name).read_text(encoding='utf-8'))


def rows():
    seen = set()
    for e in load('gre_clean.json'):
        w = e['word'].lower()
        sec = '核心' if '核心' in e['section'] else '拓展'
        yield w, e['meaning'], f'GRE逆序 · {sec}词汇 · {e["page"]:03}', e.get('ipa', '')
        seen.add(w)
    for e in load('math_raw.json'):
        w = e['word'].lower()
        if w in seen or ' ' in w:
            continue
        yield w, f'{e["pos"]} {e["meaning"]}', f'GRE数学 · {e["topic"]}', ''


def epub_notes():
    roots, examples = {}, defaultdict(list)
    for e in load('epub_entries.json'):
        w = e['word'].lower()
        for n in e['notes']:
            if n.startswith('记 词根记忆：'):
                roots[w] = n[len('记 词根记忆：'):]
            elif n.startswith('例 '):
                en = re.split('[一-龥]', n[2:])[0].strip()
                if len(en) > 9 and en[-1] in '.?!':
                    examples[w].append([en, ''])
    return roots, examples


def forms_of(w):
    out = {w}
    if w.endswith('e'):
        out |= {w + 'd', w[:-1] + 'ing', w + 's'}
    elif w.endswith('y'):
        out |= {w[:-1] + 'ies', w[:-1] + 'ied', w + 'ing', w + 's'}
    else:
        out |= {w + 's', w + 'ed', w + 'ing', w + 'es'}
    return out


def tatoeba(words):
    forms = defaultdict(set)
    for w in words:
        for f in forms_of(w):
            forms[f].add(w)
    hits = defaultdict(list)
    with bz2.open(WORK_DIR / 'en.bz2', 'rt') as f:
        for line in f:
            i, _, s, author, *_ = line.rstrip('\n').split('\t')
            if not 25 <= len(s) <= 128 or s[-1] not in '.?!' or author == '\\N' or not s[0].isupper() or BAD_SENTENCE_RE.search(s):
                continue
            low = s.lower()
            for token in set(re.findall('[a-z-]+', low)):
                for w in forms.get(token, ()):
                    if len(hits[w]) < 100:
                        hits[w].append([s, f'{i}:{author}'])
    return hits


def sentences(w, book, hits):
    result = book.get(w, [])[:]
    for pair in sorted(hits.get(w, []), key=rank_sentence):
        if len(result) >= 2:
            break
        if not any(re.sub(r'\W', '', pair[0].lower()) == re.sub(r'\W', '', a.lower()) for a, _ in result):
            result.append(pair)
    return result[:2]


def pos_of(meaning):
    tags = re.findall(r'\b(vt|vi|n|a|v|adj|adv|prep|conj|pron)\.', meaning)
    return ' / '.join(dict.fromkeys({'a': 'adj'}.get(t, t) + '.' for t in tags))


def math_ipa(words):
    ec, uk = clean.load_phonetics(words)
    out = {}
    for w in words:
        for cand in (w, w[:-1] if w.endswith('s') else ''):
            p = clean.ipa_norm_ec(ec.get(cand, '')) if cand in ec else ''
            if not p or not clean.ipa_ok(p):
                p = clean.ipa_norm_uk(uk.get(cand, '')) if cand in uk else ''
            if p and clean.ipa_ok(p):
                out[w] = p
                break
    return out


def main():
    data = list(rows())
    seg = {a['word']: a for a in load('seg_out.json')}
    wikt = load('wikt_raw.json')
    roots, book_examples = epub_notes()
    words = {w for w, *_ in data if re.fullmatch('[a-z-]+', w)}
    need_ipa = {w for w, m, u, ipa in data if not ipa and u.startswith('GRE数学')}
    ipa = math_ipa(need_ipa)
    print('ipa for math words', len(ipa), '/', len(need_ipa))
    hits = tatoeba(words)
    infl = build_gre_inflections(data, seg, wikt)
    cards, stats = [], Counter()
    for w, m, u, ipa0 in data:
        a = seg.get(w)
        if a and a.get('ev'):
            memory, src = a['desc'], 'seg'
        elif w in infl:
            memory, src = infl[w], 'infl'
        elif w in roots:
            memory, src = roots[w], 'book'
        else:
            memory, src = '', 'none'
        stats[src] += 1
        cards.append([w, m, u, pos_of(m), memory, sentences(w, book_examples, hits), ipa0 or ipa.get(w, '')])
    print(
        stats, 'cards', len(cards),
        'with 2 examples', sum(1 for c in cards if len(c[5]) == 2),
        'no examples', sum(1 for c in cards if not c[5]),
        'no ipa', sum(1 for c in cards if not c[6]),
    )
    lic = (
        'GRE词汇逆序记忆小词典 + 数学词汇附录. Examples: 雅思词汇词根+联想 EPUB and Tatoeba (CC-BY 2.0 UK). '
        'Mnemonic: root analysis validated against Wiktionary etymology (tools/decks/gre.py).'
    )
    reverse_cards = [c for c in cards if c[2].startswith('GRE逆序 · ')]
    math_cards = [c for c in cards if c[2].startswith('GRE数学 · ')]
    write_book_json('gre-reverse', 'GRE逆序', 'en', reverse_cards, license_text=lic)
    write_book_json('gre-math', 'GRE数学', 'en', math_cards, license_text=lic)


if __name__ == '__main__':
    main()
