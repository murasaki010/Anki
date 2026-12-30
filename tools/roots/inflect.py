"""Inflection backtracking and relaxed root-analysis helpers."""
import csv
import json
import re
from pathlib import Path

from . import segment as _seg

PKG_DIR = Path(__file__).resolve().parent

INFL_PAT = re.compile(
    r'\{\{(plural of|infl of|past participle of|past tense of|present participle of|'
    r'gerund of|comparative of|superlative of|third-person singular of|third person singular of|'
    r'en-past of|en-pastpt of|en-ing form|en-3rd person singular form)\|en\|([^|}]+)([^}]*)\}\}'
)


def infl_label(tpl, rest):
    if tpl == 'plural of' or 'nominal plural' in rest or 'plural' in rest:
        return '复数'
    if 'ing-form' in rest or ('participle' in tpl and 'present' in tpl) or 'gerund' in tpl:
        return '现在分词'
    if 'ed-form' in rest or 'past' in tpl:
        return '过去式/过去分词'
    if 's-verb-form' in rest or 'third' in tpl:
        return '第三人称单数'
    if 'comparative' in tpl:
        return '比较级'
    if 'superlative' in tpl:
        return '最高级'
    return ''


def _match_ending(word, lemma, normalize_ie=True):
    cands = []
    if word.startswith(lemma) and len(word) > len(lemma):
        cands.append(word[len(lemma):])
    if len(word) > len(lemma) and word[:len(lemma) + 1] == lemma + lemma[-1]:
        cands.append(word[len(lemma) + 1:])
    if lemma.endswith('y') and word.startswith(lemma[:-1]) and len(word) > len(lemma) - 1:
        cands.append(word[len(lemma) - 1:])
    if lemma.endswith('e') and word.startswith(lemma[:-1]) and len(word) > len(lemma) - 1:
        cands.append(word[len(lemma) - 1:])
    valid = ('s', 'es', 'ed', 'd', 'ing', 'er', 'est')
    if normalize_ie:
        mapping = {'ies': 'es', 'ied': 'ed', 'ier': 'er'}
        end = next((c for c in cands if mapping.get(c, c) in valid), '')
        return mapping.get(end, end)
    return next((c for c in cands if c in valid), '')


def _morph_lemma(word, end, known):
    if not (word.endswith(end) and len(word) - len(end) >= 3):
        return ''
    stem = word[:-len(end)]
    cands = (
        stem,
        stem + 'e',
        stem[:-1] if len(stem) >= 2 and stem[-1] == stem[-2] else '',
        stem[:-1] + 'y' if stem.endswith('i') and end in ('ing', 'ed') else '',
    )
    return next((cand for cand in cands if cand and cand in known), '')


def load_basewords_gloss(ecdict_path=None, needed=()):
    gloss = json.loads((PKG_DIR / 'basewords.json').read_text(encoding='utf-8'))
    missing = set(needed) - set(gloss)
    if missing and ecdict_path and Path(ecdict_path).exists():
        with open(ecdict_path, encoding='utf-8') as f:
            for row in csv.DictReader(f):
                k = row['word'].lower()
                if k in missing and k not in gloss:
                    tr = re.sub(r'\[[^\]]*\]', '', row.get('translation') or '').replace('(使)', '使')
                    m = re.search(r'[\u4e00-\u9fff][^，；,;。\\\n()（）\[\]]*', tr)
                    if m:
                        gloss[k] = re.sub(
                            r'(?<=[\u4e00-\u9fff])(?:adv|adj|prep|pron|conj|num|art|a|n|v|d|vt|vi)$',
                            '',
                            m.group(0),
                        )[:8]
    return gloss


def _append_infl_token(base_toks, end, lab, meaning):
    toks = list(base_toks) + [
        (
            end,
            {
                'kind': 'S',
                'key': end,
                'gloss': lab,
                'forms': [end],
                'tail': '{X}的' if lab in ('现在分词', '过去式/过去分词') else '{X}',
                'src': [],
                'src_n': [],
            },
        )
    ]
    return _seg.describe(toks, meaning)


def analyze_relaxed(words, meanings, wikt, seg_out, cache_path):
    """Run relaxed root analysis (for builtins/IELTS) with JSON caching."""
    _seg.BASE.update(seg_out)
    cache_path = Path(cache_path)
    seg_extra = json.loads(cache_path.read_text(encoding='utf-8')) if cache_path.exists() else {}
    et_cache = {}
    trying = set()

    def et_of(w):
        if w not in et_cache:
            et_cache[w] = _seg.etym_text(wikt.get(w))
        return et_cache[w]

    def weak_ok(a, w):
        if not a:
            return False
        for tk_t, e in a['toks']:
            if not isinstance(e, dict):
                continue
            if e['kind'] == 'B' and _seg.evidenced(e, et_of(w), w, tk_t) != 2:
                return False
            if e['kind'] == 'R':
                lv = _seg.evidenced(e, et_of(w), w, tk_t)
                if len(_seg.strip_acc(e['key'])) <= 3 and lv != 2:
                    return False
                if lv < 1:
                    return False
        return True

    def base_ok(w):
        if w in _seg.BASE and _seg.BASE[w].get('ev'):
            return True
        if w not in wikt or w in trying:
            return False
        trying.add(w)
        a = _seg.analyze(w, '', et_of(w))
        ok = bool(a) and (a['ev'] or weak_ok(a, w) or chain_ok(a, w))
        if ok:
            _seg.BASE[w] = dict(a, ev=True)
        trying.discard(w)
        return ok

    def chain_ok(a, w):
        cum, cuts = '', []
        for tk_t, e in a['toks']:
            if not isinstance(e, dict):
                continue
            cum += tk_t
            if len(cum) >= 4 and cum != w and e['kind'] in ('R', 'B') and base_ok(cum):
                return True
            cuts.append(len(cum))
        for i in cuts:
            for j in cuts:
                if j > i and j - i >= 4 and w[i:j] != w and base_ok(w[i:j]):
                    return True
        return False

    for w in words:
        if w in seg_out or w in seg_extra or not re.fullmatch('[a-z-]+', w):
            continue
        a = _seg.analyze(w, meanings.get(w, ''), et_of(w))
        if a and (a['ev'] or weak_ok(a, w) or chain_ok(a, w)):
            seg_extra[w] = a
    cache_path.write_text(json.dumps(seg_extra, ensure_ascii=False), encoding='utf-8')
    return seg_extra


def build_builtins_inflections(words, wikt, seg_out, seg_extra, ecdict_path):
    """Build inflection map + baseword glosses for builtins/IELTS enrichment."""
    infl = {}
    for w, t in wikt.items():
        if not t or ' ' in w:
            continue
        m = INFL_PAT.search(t)
        if not m:
            continue
        lemma, rest = m.group(2).lower(), m.group(3)
        end = _match_ending(w, lemma, normalize_ie=True)
        lab = infl_label(m.group(1), rest)
        if lab == '第三人称单数' and any(x[0] == 'plural of' for x in INFL_PAT.findall(t)):
            lab = '复数'
        if end and lab:
            infl.setdefault(w, (lemma, end, lab))

    basewords_gloss = load_basewords_gloss(ecdict_path, needed={l for l, _, _ in infl.values()})
    known_seg = set(seg_out) | set(seg_extra)
    for w in words:
        if w in infl or w in seg_out or ' ' in w:
            continue
        for end, lab in (('ing', '现在分词'), ('ed', '过去式/过去分词'), ('er', '比较级'), ('est', '最高级')):
            lem = _morph_lemma(w, end, known_seg)
            if lem:
                infl[w] = (lem, end, lab)
                break

    for w in list(infl):
        if w in basewords_gloss and infl[w][1] in ('s', 'es', 'd', 'er', 'est'):
            del infl[w]
        elif infl[w][1] in ('s', 'es') and infl[w][0] not in basewords_gloss:
            del infl[w]

    return infl, basewords_gloss


def inflect_desc(word, meaning, infl_entry, seg_out, seg_extra, basewords_gloss, fallback_meanings):
    lemma, end, lab = infl_entry
    if lab == '第三人称单数' and meaning.strip().startswith('n'):
        lab = '复数'
    base = seg_out.get(lemma) or seg_extra.get(lemma)
    if base and base.get('toks'):
        return _append_infl_token(base['toks'], end, lab, meaning)
    g = basewords_gloss.get(lemma) or _seg.clean_mean(fallback_meanings.get(lemma, ''))
    m2 = _seg.clean_mean(meaning)
    return f'{lemma} ({g}) + {end} ({lab}) → {m2}' if g else f'{lemma} + {end} ({lab}) → {m2}'


def build_gre_inflections(data, seg, wikt):
    """Build inflection descriptions for GRE cards whose lemmas have root analyses."""
    out = {}
    for w, m, _u, _ipa0 in data:
        if ' ' in w or w in seg:
            continue
        lemma, end, lab = '', '', ''
        t = wikt.get(w) or ''
        mm = INFL_PAT.search(t)
        if mm:
            lemma, rest = mm.group(2).lower(), mm.group(3)
            lab = infl_label(mm.group(1), rest)
        else:
            for e, l in (('ing', '现在分词'), ('ed', '过去式/过去分词'), ('er', '比较级'), ('est', '最高级')):
                if w.endswith(e) and len(w) - len(e) >= 3:
                    lemma = _morph_lemma(w, e, seg)
                    end, lab = e, l
                    break
        if not lab or lemma not in seg or not seg[lemma].get('toks'):
            continue
        if mm:
            end = _match_ending(w, lemma, normalize_ie=False) or end
        if lab == '第三人称单数' and m.strip().startswith('n'):
            lab = '复数'
        out[w] = _append_infl_token(seg[lemma]['toks'], end, lab, m)
    return out
