"""Compile the IELTS word lists into enriched, keyed flashcards (site/decks/builtins.js)."""
import json
import re
import zipfile
from collections import Counter

from tools.roots import (
    analyze_relaxed,
    build_builtins_inflections,
    families,
    inflect_desc,
)
from . import DATA_DIR, GRE_WORK, WORK_DIR, write_book_json
from .corpus import load_ielts_corpus, rank_sentence

# Section headings in the Cambridge wordlist, in reading order.
SECTIONS = {
    'n.': 'adolescent era behaviour capsule petrochemicals accounting billboard bureaucrat burrow condensation cyberspace archive catastrophe stem biofuel assets bias animation',
    'adj.': 'apprehensive abrupt anti-social bacterial analytical catchy breathtaking appalling astronomical cutting-edge chic frantic tranquil catastrophic current eco-friendly bankrupt hostile biased abominable',
    'v.': 'excavate conform absorb assure attract miscalculate flourish demolish abandon migrate aggravate breed capture amalgamate jail assert',
    'phr.': 'pressed for time|follow accepted behaviour|a process of trial and error|leader of the opposition|a must-have item|concrete jungle|do more harm than good|a storm in a teacup|carbon neutral|calculated risk|capital punishment|accept the consequences of|become famous overnight|a matter of taste',
}
STARTS = {w: tag for tag, seq in SECTIONS.items() for w in seq.split('|' if tag == 'phr.' else ' ')}
STARTS.update({
    'acid rain': 'n.', 'light year': 'n.', 'induce': 'v.', 'means tested': 'adj.', 'social welfare': 'n.',
    'mugging': 'n.', 'merchandising': 'n.', 'petty crime': 'n.', 'robbery': 'n.', 'credit rating': 'n.',
    'keep track of': 'phr.', 'the latest trend': 'n.', 'self-centred': 'adj.',
})


def book_ipa(meaning):
    match = re.match(r'^\[([^\]]+)\]', meaning)
    if not match:
        return ''
    return match[1].replace(' ', '').translate(str.maketrans("'ˋ:I", 'ˈˈːɪ'))


def main():
    rows, words, notes, examples, forms, hits = load_ielts_corpus()
    related = families(WORK_DIR / 'wn.zip', words)

    extra = {}
    for line in (DATA_DIR / 'extra.txt').read_text(encoding='utf-8').splitlines():
        word, *sents = line.split('|')
        extra[word.replace('standpoint t', 'standpoint')] = [[s, ''] for s in sents]
    notes.update(line.split('|', 1) for line in (DATA_DIR / 'memory.txt').read_text(encoding='utf-8').splitlines())

    wikt = json.loads((GRE_WORK / 'wikt_raw.json').read_text(encoding='utf-8'))
    seg_out = {a['word']: a for a in json.loads((GRE_WORK / 'seg_out.json').read_text(encoding='utf-8')) if a['ev']}
    word_meanings = {w.lower(): m for w, m, _u in rows}
    seg_extra = analyze_relaxed(words, word_meanings, wikt, seg_out, GRE_WORK / 'seg_builtins.json')
    print('builtins root analyses', len(seg_extra), '+', sum(1 for w in words if w in seg_out), 'from GRE pass')

    infl, basewords_gloss = build_builtins_inflections(
        words, wikt, seg_out, seg_extra, WORK_DIR / 'ecdict.csv'
    )
    book_roots = {}
    for e in json.loads((GRE_WORK / 'epub_entries.json').read_text(encoding='utf-8')):
        for n in e['notes']:
            if n.startswith('记 词根记忆：'):
                book_roots[e['word'].lower()] = n[len('记 词根记忆：'):]

    tag = 'n.'

    def pos(w, m, unit):
        nonlocal tag
        if unit.startswith('剑桥'):
            tag = STARTS.get(w, tag)
            if w in ('means tested', 'carbon neutral'):
                return 'adj.'
            if w in ('carbon dioxide', 'status quo', 'light year', 'old-age pension', 'acid rain'):
                return 'n.'
            if ' ' in w:
                return 'phr.'
            return tag
        tags = re.findall(r'\b(vt|vi|n|a|v|ad|adj|adv|conj|prep|pron)\.', m)
        return ' / '.join(dict.fromkeys({'a': 'adj', 'ad': 'adv'}.get(t, t) + '.' for t in tags)) or 'phr.'

    def sentences(w):
        result = extra.get(w, [])[:]
        pool = hits.get(w, [])[:]
        for s, _ in examples[w]:
            s = s.replace(' - ', '-').replace('；', '; ').replace('!Send', '! Send')
            if re.match('[A-Z]:', s) or len(s) > 205:
                continue
            if (
                w not in ('bring around/round', 'as if/though', 'as for/to', 'bump into', 'snap up', 'bring out')
                and w not in s.lower()
                and not any(w in forms.get(t, ()) for t in re.findall('[a-z-]+', s.lower()))
            ):
                continue
            pool.append([s, ''])
        for pair in sorted(pool, key=rank_sentence):
            if len(result) >= 2:
                break
            s = pair[0].lower()
            if not any(re.sub(r'\W', '', s) == re.sub(r'\W', '', a.lower()) for a, _ in result):
                result.append(pair)
        return result

    def memory(w, m, ss):
        if w in seg_out:
            return seg_out[w]['desc']
        if w in infl and not (seg_extra.get(w) or {}).get('ev'):
            return inflect_desc(w, m, infl[w], seg_out, seg_extra, basewords_gloss, word_meanings)
        if w in seg_extra:
            return seg_extra[w]['desc']
        if w in book_roots:
            return book_roots[w]
        if w in notes and notes[w].startswith('词根记忆：'):
            return notes[w][len('词根记忆：'):]
        if w in infl:
            return inflect_desc(w, m, infl[w], seg_out, seg_extra, basewords_gloss, word_meanings)
        if ' ' in w:
            parts = w.split()
            i = max(1, len(parts) // 2)
            return f'意群记忆：{" ".join(parts[:i])} / {" ".join(parts[i:])} → {m}'
        if w in related:
            stem = related[w]
            prefix = ''
            for a, b in zip(w, stem):
                if a != b:
                    break
                prefix += a
            return f'词族记忆：{w} ↔ {stem}。圈出共同的 {prefix}，对比两个词的结尾。'
        if w.startswith('mis') and w[3:] in (
            'calculate', 'inform', 'diagnose', 'manage', 'understand', 'interpret', 'lead', 'judge', 'trust'
        ):
            return f'构词记忆：mis-（错误地、不当地）+ {w[3:]} → {m}'
        for suffix, hint in [
            ('ness', '性质、状态'), ('less', '缺乏'), ('ful', '充满'), ('ment', '行为或结果'),
            ('tion', '行为或结果'), ('able', '能够、可以'), ('ism', '观念或现象'), ('ity', '性质或状态'),
            ('ous', '具有某种性质'), ('ive', '具有某种特征'), ('ly', '方式或程度'),
        ]:
            if w.endswith(suffix) and len(w) > len(suffix) + 3 and w not in (
                'archive', 'eco-friendly', 'world-famous', 'business', 'witness', 'family', 'friendly',
                'likely', 'lovely', 'lonely', 'early', 'assembly', 'supply', 'apply', 'reply', 'fly',
                'rely', 'table', 'vehicle',
            ):
                return f'词尾记忆：{w} 以 -{suffix} 结尾。这个词尾常提示“{hint}”。'
        for s, _ in ss:
            tokens = re.findall(r"[\w’'-]+", s)
            for i, t in enumerate(tokens):
                if w == t.lower() or w in forms.get(t.lower(), ()):
                    part = ' '.join(tokens[max(0, i - 2):i + 3])
                    return f'语境记忆：{part}。遮住 {t}，根据前后词回想它。'
        raise ValueError(w)

    pronunciations = {w.lower(): book_ipa(m) for w, m, _ in rows if book_ipa(m)}
    pronunciations.update(line.split() for line in (DATA_DIR / 'ipa.txt').read_text(encoding='utf-8').splitlines())

    def phonetic(word, meaning):
        if book_ipa(meaning):
            return book_ipa(meaning)
        return re.sub(r"[a-zç'-]+", lambda match: pronunciations[match[0]], word.lower()).replace('/', ' | ')

    out = []
    errors = []
    for word, m, u in rows:
        w = word.lower()
        ss = sentences(w)
        label = pos(w, m, u)
        if len(ss) != 2:
            errors.append(w)
            continue
        hint = memory(w, m, ss)
        assert label and hint and ss[0][0].casefold() != ss[1][0].casefold(), word
        out.append([word, m, u, label, hint, ss, phonetic(word, m)])
    if errors:
        raise ValueError(errors)
    assert len(out) == 4165
    print(Counter(row[4].split('：')[0] for row in out).most_common(14))
    with zipfile.ZipFile(WORK_DIR / 'wn.zip') as wn:
        license_text = '\n'.join(line.rstrip() for line in wn.read('wordnet/LICENSE').decode().splitlines())
    cambridge_rows = [r for r in out if r[2].startswith('剑桥进阶 · ')]
    redbook_rows = [r for r in out if r[2].startswith('红宝书 · ')]
    write_book_json('cambridge', '剑桥进阶', 'en', cambridge_rows, license_text=license_text)
    write_book_json('hongbaoshu', '红宝书', 'en', redbook_rows, license_text=license_text)


if __name__ == '__main__':
    main()
