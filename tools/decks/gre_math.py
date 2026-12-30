"""Parse the maths vocabulary appendix (OCR pages 238-252): single-column 'term 中文' lines with headings."""
import json
import re

from . import GRE_WORK

HERE = str(GRE_WORK)

PAGES = range(238, 253)
HEAD = re.compile(r'^(?:[\u4e00-\u9fff]+[-—一–][\u4e00-\u9fff、]+|实际应用)$')
FIX = {
    'Ieast common multiple': 'least common multiple', 'improper fractio': 'improper fraction', 'proper fractio': 'proper fraction',
    'vulgar fraction/common fractio': 'vulgar fraction/common fraction', 'simple fractio': 'simple fraction', 'complex fractio': 'complex fraction',
    'decimal fractio': 'decimal fraction', 'neglgible': 'negligible', 'closest approximatio': 'closest approximation', 'direct proportio': 'direct proportion',
    'radical sign/root sig': 'radical sign/root sign', 'arithmetic mea': 'arithmetic mean', 'weighted mea': 'weighted mean', 'geometric mea': 'geometric mean',
    'standard deviatio': 'standard deviation', 'probability distributio': 'probability distribution', 'freguency distributio': 'frequency distribution',
    'normal distributio': 'normal distribution', 'standard normal distributio': 'standard normal distribution', 'factorial notatio': 'factorial notation',
    'prime factorizatio': 'prime factorization', 'less tha': 'less than', 'greater tha': 'greater than', 'no less tha': 'no less than', 'no more tha': 'no more than',
    'no solutio': 'no solution', 'invert a fractio': 'invert a fraction', 'equivalent equatio': 'equivalent equation', 'linear equatio': 'linear equation',
    'inverse functio': 'inverse function', 'trigonometric functio': 'trigonometric function', 'complementary functio': 'complementary function',
    'geometrc progressio': 'geometric progression', 'arithmetic processio': 'arithmetic progression', 'perpendicular 7': 'perpendicular', 'intercepts n2': 'intercepts',
    'a straignt line': 'a straight line', 'alterate angle': 'alternate angle', 'extenior angle': 'exterior angle', 'bypotenuse': 'hypotenuse', 'regular polygo': 'regular polygon',
    'regular solid/regular polyhedro': 'regular solid/regular polyhedron', 'cross sectio': 'cross section', 'a unique solutio': 'a unique solution', 'xy-planes': 'xy-plane',
    'from subtract': 'subtract from', 'vertex an gle': 'vertex angle', 'relative frequency distribution s': 'relative frequency distributions', 'freguency distribution': 'frequency distribution', 'angle measurement in': 'angle measurement in degrees', 'the difference of A and BA': 'the difference of A and B',
    'the product of A and BA': 'the product of A and B', 'the sum of A and B/the total of A and B. A': 'the sum of A and B / the total of A and B',
    'geometrc progression': 'geometric progression', 'arithmetic procession': 'arithmetic progression', 'lengthn.': 'length n.', 'walln.': 'wall n.', 'in tur': 'in turn', 'xy-planes': 'xy-plane', 'perpendicular 7': 'perpendicular', 'intercepts n2': 'intercepts', 'bypotenuse': 'hypotenuse', 'Satisfy': 'satisfy', 'neglgible': 'negligible', 'the ratio of A to B is..': 'the ratio of A to B', 'be direct (inverse ) proportion at/to': 'be direct (inverse) proportion to', 'sequences of numbers ；': 'sequences of numbers',
    '1Lm line/1 and m are perpendicular': 'l ⊥ m (line l and m are perpendicular)',
 'A an d BA': 'A and B', 'an d B A': 'and B', 'A an d B': 'A and B',
    'divided e|enly': 'divided evenly', 'at ran dom': 'at random', 'to/roun d to': 'to/round to', 'grid lin es': 'grid lines', 'equally likely e|ent': 'equally likely event',
 'the union of A and BA': 'the union of A and B', 'the intersection of A and BA': 'the intersection of A and B',
}


def fix(en):
    en = en[0].lower() + en[1:] if len(en) > 1 and en[0].isupper() and not en[1].isupper() and not en.startswith(('A ', 'X-', 'Venn', 'Pythagorean', 'Point')) else en
    return FIX.get(en, FIX.get(en.rstrip('.'), en))


def rows(page):
    lines = [l for l in json.load(open(f'{HERE}/ocrout/p-{page:03d}.json'))['lines']
             if l['y'] < 1900 and l['x'] < 900 and l['text'].strip()]
    lines.sort(key=lambda l: (l['y'], l['x']))
    out = []
    for l in lines:
        if out and abs(l['y'] - out[-1][0]['y']) < 22:
            out[-1].append(l)
        else:
            out.append([l])
    return [' '.join(x['text'].strip() for x in sorted(r, key=lambda l: l['x'])) for r in out]


POS_RE = re.compile(r'(?:^|\s)(?P<pos>n|v|adj|adv|prep|conj|pron|art|num)\.\s*(?P<pre>[A-Za-z]{0,3})\s*$')
ZH_FIX = {
    '连续的整效': '连续的整数', '从⋯減⋯•': '从…减…', '減少了': '减少了', '国年': '闰年', '成反比': '成正（反）比', '数列 山ila slovuin': '数列',
    '斜三角形': '斜的；斜三角形的', '是B的2倍': 'A 是 B 的 2 倍', '比B（A/B）': 'A 与 B 的比（A/B）', '减去B': 'A 减去 B', '乘以B': 'A 乘以 B',
    '是B的除数（约数）（B/A）': 'A 是 B 的除数（约数）', '是B的子集': 'A 是 B 的子集', '里面的X是B里面X的': 'A 里面的 X 是 B 里面 X 的两倍以上',
    '（三角形等）顶角，顶点': '顶角，顶点', '线1与线m垂直': '线 l 与线 m 垂直', '与B的并集': 'A 与 B 的并集', '与B的交集': 'A 与 B 的交集', '与B的差': 'A 与 B 的差', '与B的乘积': 'A 与 B 的乘积', '与B的和': 'A 与 B 的和',
}


def main():
    entries = []
    topic = ''
    for p in PAGES:
        for t in rows(p):
            t = re.sub(r'\s+', ' ', t).strip()
            if HEAD.match(t):
                topic = t.replace('一', '-').replace('—', '-').replace('–', '-')
                continue
            zm = re.search(r'[\u4e00-\u9fff]', t)
            if not zm:
                continue
            en, zh = t[:zm.start()].strip(), t[zm.start():].strip()
            en = re.sub(r'\s+', ' ', en.lstrip(' ,.;，').replace('（', ' (').replace('）', ') '))
            if en.endswith('('):
                en, zh = en[:-1].strip(), '（' + zh
            en = en.strip()
            en = re.sub(r'\s+A$', '', en) if re.search(r'\bA\b.*\bA\b', en) else en
            en = re.sub(r'\bBA\b', 'B', en)
            en = fix(en)
            pos = pre = ''
            pm = POS_RE.search(en)
            if pm:
                en, pos, pre = en[:pm.start()].strip(), pm.group('pos') + '.', pm.group('pre')
            en = fix(en.strip(' ,.;'))
            en = re.sub(r'(?<=[a-z])1$', '', en)
            if len(en) < 2 or re.search(r'^\d|[=]', en):
                continue
            zh = zh.replace('(', '（').replace(')', '）')
            zh = re.sub(r'公式和换算.*$', '', zh)
            zh = re.sub(r'\s+（', '（', zh).strip()
            zh = ZH_FIX.get(zh, zh)
            if hm := re.search(r'((?:代数|几何)[—\-–][\u4e00-\u9fff、]+|实际应用)$', zh):
                topic, zh = hm.group(1).replace('—', '-'), zh[:hm.start()]
            if zh.count('（') > zh.count('）'):
                zh = zh[:zh.rindex('（')]
            zh = (pre + ' ' + zh).strip() if pre else zh
            if not zh:
                continue
            entries.append({'word': en, 'pos': pos, 'meaning': zh, 'topic': topic, 'page': p})
    seen = set()
    uniq = []
    for e in entries:
        k = e['word'].lower()
        if k in seen:
            continue
        seen.add(k)
        uniq.append(e)
    json.dump(uniq, open(f'{HERE}/math_raw.json', 'w'), ensure_ascii=False, indent=0)
    print(len(entries), 'rows ->', len(uniq), 'unique')
    for e in uniq:
        print(e['topic'], '|', e['word'], '|', e['pos'], '|', e['meaning'])
    print(sorted(set(e['topic'] for e in uniq)))


if __name__ == '__main__':
    main()
