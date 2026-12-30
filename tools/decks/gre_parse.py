"""Parse Apple Vision OCR output (ocrout/*.json) of the GRE 逆序小词典 into entries.

Layout (core/extended sections): left column = headword (right-aligned), right column =
"［IPA］pos. 中文释义" (all lines of a page share the same left x), optional continuation lines,
and sometimes a second def line for the same headword (another POS). Column positions drift
from page to page, so split adaptively per page.
"""
import glob
import json
import re
import statistics

from . import GRE_WORK

HERE = str(GRE_WORK)
CORE = range(11, 128)      # book pages 1–117
EXT = range(128, 238)      # book pages 118–227
MATH = range(238, 253)     # book pages 228–242

BRACKET_CLOSE = re.compile(r'[］\]」〕]')
POS = re.compile(r'^(?:n|v|vt|vi|adj|adv|a|ad|prep|conj|pron|num|art|int|aux)\.', re.I)


def looks_like_def(t):
    t = t.lstrip('•·.。,，-—_*|/\\ ')
    if t and t[0] in '［[【(（':
        return True
    return BRACKET_CLOSE.search(t[:30]) is not None and not re.match(r'^[A-Za-z]+$', t)


def page_lines(p):
    lines = []
    for l in p['lines']:
        t = l['text'].strip()
        if not t:
            continue
        if re.fullmatch(r'\d{1,3}', t) and l['y'] > 1900:
            continue
        if (l['h'] > 50 and len(t) <= 4) or t in ('核心词汇', '拓展词汇'):
            continue
        lines.append({**l, 'cy': l['y'] + l['h'] / 2, 't': t, 'right': l['x'] + l['w']})
    lines.sort(key=lambda l: l['cy'])
    return lines


def parse_page(p, book_page, title):
    lines = page_lines(p)
    defs = [l for l in lines if looks_like_def(l['t']) and looks_like_def(l['t'].lstrip('•·.。,，-—_*|/\\ ')) and l['t'].lstrip('•·.。,，-—_*|/\\ ')[0] in '［[【(（']
    if not defs:
        return [{'word': l['t'], 'raw': '', 'page': book_page, 'section': title, 'y': l['cy'], 'problem': 'no-defs-on-page'} for l in lines]
    def_x = statistics.median(l['x'] for l in defs)
    # Occasionally the OCR merges a headword with its def line ("dawdle［dordl］v. ..."): split it.
    for l in list(lines):
        m = re.match(r"^([A-Za-z][A-Za-z' -]{1,30}?)\s*([［\[【].*)$", l['t'])
        if m and looks_like_def(m.group(2)):
            lines.remove(l)
            frac = len(m.group(1)) / len(l['t'])
            lines.append({**l, 't': m.group(1).strip(), 'x': l['x'], 'w': l['w'] * frac * 0.6, 'right': l['x'] + l['w'] * frac * 0.6, 'col': 'L', 'cy': l['cy']})
            lines.append({**l, 't': m.group(2), 'x': def_x, 'w': l['w'] * (1 - frac), 'right': l['x'] + l['w'], 'col': 'R', 'cy': l['cy']})
    lines.sort(key=lambda l: l['cy'])
    for l in lines:
        if 'col' in l:
            continue
        if l['x'] >= def_x - 15:
            l['col'] = 'R'
        elif l['right'] <= def_x - 20:
            l['col'] = 'L'
        else:
            l['col'] = '?'
    heads = [l for l in lines if l['col'] == 'L']
    entries = [{'word': h['t'], 'raw': [], 'page': book_page, 'section': title, 'y': h['cy']} for h in heads]
    for r in lines:
        if r['col'] == 'L':
            continue
        # owner = last headword whose centre is not below this line (allow 15px slack)
        owner = None
        for e in entries:
            if e['y'] <= r['cy'] + 15:
                owner = e
        if owner is None:
            entries.append({'word': '', 'raw': [r['t']], 'page': book_page, 'section': title, 'y': r['cy'], 'problem': 'orphan-def' if looks_like_def(r['t']) else 'orphan-continuation'})
        else:
            owner['raw'].append(r['t'])
            if r['col'] == '?':
                owner.setdefault('warn', []).append('ambiguous-x:' + r['t'][:20])
    for e in entries:
        raw = e['raw']
        if isinstance(raw, list):
            if not raw:
                e['problem'] = 'no-def'
            else:
                # a wrapped continuation can sort before a tall def box; put the def line first
                k = next((i for i, t in enumerate(raw) if looks_like_def(t)), None)
                if k is None:
                    e['problem'] = 'continuation-before-def'
                elif k > 0 and not any(looks_like_def(t) for t in raw[:k]):
                    raw.insert(0, raw.pop(k))
            e['raw'] = ' '.join(raw)
    entries.sort(key=lambda e: e['y'])
    return entries


def parse_section(pages, idx_range, title):
    out = []
    for i in idx_range:
        out += parse_page(pages[i], i - 10, title)
    return out


if __name__ == '__main__':
    pages = [json.load(open(f)) for f in sorted(glob.glob(HERE + '/ocrout/*.json'))]
    out = parse_section(pages, CORE, '核心词汇') + parse_section(pages, EXT, '拓展词汇')
    json.dump(out, open(HERE + '/entries_raw.json', 'w'), ensure_ascii=False, indent=0)
    probs = [e for e in out if e.get('problem') or e.get('warn')]
    print('entries', len(out), 'problems', len(probs))
    for e in probs:
        print(e['page'], e.get('problem') or e.get('warn'), repr(e['word']), repr(e['raw'][:70]))
