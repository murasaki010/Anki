#!/usr/bin/env python3
"""严格全切分 + Wiktionary 词源证据校验 + 红宝书风格描述。
用法: python3 -m tools.roots.segment [N]   → 统计 + N 条样卡
"""
import json, re, sys, unicodedata
from collections import Counter
from pathlib import Path
from . import table as roottable, roots_affix, roots_am, roots_nz, roots_extra, roots_bulk, roots_bulk2

roottable.index()
FORMS = roottable.FORMS
PKG_DIR = Path(__file__).resolve().parent
ROOT = PKG_DIR.parents[1]
WORK = ROOT / 'work'
W = str(WORK / 'gre')
_BASEWORDS_PATH = PKG_DIR / 'basewords.json'
LINK = set('iouea')          # 连接元音（希腊/拉丁复合词）
BASEWORDS = {k: re.sub(r'^一[种个项位名句张条](?=.)', '', re.sub(r'[<>\[\]【】]|美口|某口|口', '', re.sub(r'(?<=[\u4e00-\u9fff])(?:adv|adj|prep|pron|conj|num|art|a|n|v|d|vt|vi)\.?$', '', v))) for k, v in json.load(open(_BASEWORDS_PATH, encoding='utf-8')).items() if not re.match(r'^的(过去式|复数|现在分词|过去分词|第三人称|比较级|最高级)', v)} if _BASEWORDS_PATH.exists() else {}   # 去尾 pos 标记（bold 大胆的n.）、去"一种"前缀、去 <口>【美口】等标记、丢屈折形释义（hove 的过去式）
BINF = {}   # 基础词的屈折形 → 原形（taking→take, walked→walk, owned→own）
for _bw in list(BASEWORDS):
    if len(_bw) < 3: continue
    for _sf in ('ing', 'ed', 'er'):
        if _bw + _sf not in BASEWORDS: BINF.setdefault(_bw + _sf, _bw)                       # walking→walk
        if _bw.endswith('e') and _bw[:-1] + _sf not in BASEWORDS: BINF.setdefault(_bw[:-1] + _sf, _bw)   # taking→take
        if _bw[-1] not in 'aeiouwxy' and _bw[-2] in 'aeiou' and _bw + _bw[-1] + _sf not in BASEWORDS: BINF.setdefault(_bw + _bw[-1] + _sf, _bw)   # running→run
    for _sf in ('es', 's'):
        if _bw + _sf not in BASEWORDS: BINF.setdefault(_bw + _sf, _bw)                       # walks→walk
    if _bw.endswith('e') and _bw[:-1] + 'd' not in BASEWORDS: BINF.setdefault(_bw[:-1] + 'd', _bw)   # owned→own, liked→like（不收 well+d）
BINF = {k: v for k, v in BINF.items() if len(k) >= 4}
SUFSTART = ('ing', 'ed', 'er', 'est', 'ly', 'ness', 'ment', 'ion', 'able', 'ible', 'ful', 'less', 'ish', 'ive', 'ous', 'en', 'es', 'al', 'ial', 'ic', 'ate', 'ify', 'ize', 'ise', 'ity', 'ance', 'ence', 'tion', 'sion', 'ure', 'ary', 'ory', 'ee', 'ess', 'ism', 'ist', 'ant', 'ent', 'y', 'or', 'er')
_JUNK_GLOSS = re.compile(r'某种|[\[\]【】<>]|^的(过去式|复数|现在分词|过去分词|第三人称)')
def bw_entry(piece):
    g = BASEWORDS[piece]
    if _JUNK_GLOSS.search(g):
        g2 = ecdict_gloss(piece)
        if g2 and not _JUNK_GLOSS.search(g2): g = g2
    return {'kind': 'B', 'key': piece, 'gloss': g, 'forms': [piece], 'src': [], 'src_n': [], 'pos': ''}
# 拉丁前缀同化：结尾辅音被下一个辅音同化 (sub+fix→suf, ob+pose→op, com+lect→col, in+legal→il)
for _e in list(roottable.ENTRIES):
    if _e['kind'] == 'P':
        for _f in _e['forms']:
            if len(_f) >= 2 and _f[-1] in 'bdfgkmnprt' and _f[-2] not in 'aeiou':
                for _c in 'bdfgklmnprst':
                    _nf = _f[:-1] + _c
                    if _nf not in _e['forms']:
                        _e['forms'].append(_nf); FORMS.setdefault(_nf, []).append(_e)
MAXPRE, MAXSUF, MAXROOT = 3, 4, 2

# ---------- 证据：英文词源段 ----------
def neg_like(meaning):
    return bool(re.search(r'不|无|非|未|没|反|否|缺|剥夺|取消|相反|厌|拒|抗|防|避|除|去|止|禁|免|脱|消|散|失|退|逆|背|错|伪|假|空|零|缺少|缺乏|拒绝|麻|钝', meaning))

def word_pos(meaning):
    m = re.match(r'\s*(n|v|adj|adv|a|vt|vi|v\.|aux)\.?', meaning)
    return {'n': 'n', 'v': 'v', 'vt': 'v', 'vi': 'v', 'v.': 'v', 'aux': 'v', 'adj': 'a', 'a': 'a', 'adv': 'd'}.get(m.group(1), '') if m else ''

GR = {'α':'a','β':'b','γ':'g','δ':'d','ε':'e','ζ':'z','η':'e','θ':'th','ι':'i','κ':'k','λ':'l','μ':'m','ν':'n','ξ':'x','ο':'o','π':'p','ρ':'r','σ':'s','ς':'s','τ':'t','υ':'u','φ':'ph','χ':'kh','ψ':'ps','ω':'o'}
PRODUCTIVE_RE = re.compile(r'(?:i|e|y)?(?:ion|ition|ition[sd]?|ist|ous|ness|ism|ment|ing|er|or|able|ible|ity|ities|ful|less|ly|ship|hood|ian|ive|ic|ous|acy|ant|ent|ee|ess|ism|ist|itude|itude[s]?)$|(?:abl|abil|ibl|ibil)(?:ity|ities)$')
def strip_acc(s):
    """小写、去重音；希腊/拉丁转写归一：y→u, c→k, v→u；希腊字母转拉丁。"""
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn').lower()
    s = ''.join(GR.get(c, c) for c in s)
    return s.replace('y', 'u').replace('c', 'k').replace('v', 'u')

for _e in roottable.ENTRIES:
    _e['src_n'] = [strip_acc(x) for x in _e['src']]
SUFKEYS = {e['key'] for e in roottable.ENTRIES if e['kind'] == 'S'}
DUAL_POS = {k for k in SUFKEYS if len({e['pos'] for e in FORMS.get(k, []) if e['kind'] == 'S' and e.get('pos') in ('n', 'a', 'v')}) >= 2} if 'FORMS' in globals() else set()
NEGKEYS = {e['key'] for e in roottable.ENTRIES if e['kind'] == 'P' and e.get('neg')}
PFORMS = {f for e in roottable.ENTRIES if e['kind'] == 'P' for f in e['forms']} | {e['key'] for e in roottable.ENTRIES if e['kind'] == 'P'}   # 前缀的全部表面形式（含 assimilation）


def etym_text(t):
    if not t: return ''
    m = re.search(r'==English==\n(.*?)(?=\n==[A-Z][a-z]+==\n|\Z)', t, re.S)
    if not m: return ''
    body = m.group(1)
    e = re.search(r'===Etymology[^\n]*\n(.*?)(?=\n==={1,2}[^=\n]|\n==[^=]|\Z)', body, re.S)   # 到下一个 ===/==== 标题为止
    txt = e.group(1) if e else body
    if not e:
        m2 = re.search(r'\n(?:#|==|\{\{en-)', txt)
        if m2: txt = txt[:m2.start()]
    txt = re.sub(r'<ref[^>]*>.*?</ref>|<ref[^>]*/>', ' ', txt, flags=re.S)
    return strip_acc(txt)

_PAIRS = (('k', 'c'), ('u', 'v'), ('u', 'y'), ('i', 'y'))
def _restore(p, surf):
    """模板成分（归一化拼写）映射回原词拼写作词条：k→c、u→v/y、i→y 及 1 处元音变化时用原拼写，多出的尾字母（e）保留。"""
    def ok(a, b): return a == b or (a, b) in _PAIRS or (a in 'aeiou' and b in 'aeiou')
    def dn(q): return ''.join(b if (a, b) in _PAIRS else a for a, b in zip(q, surf)) + q[len(surf):]   # 按位把归一化字母换回原拼写
    if len(p) == len(surf): return surf if all(ok(a, b) for a, b in zip(p, surf)) else dn(p)
    if len(p) == len(surf) + 1 and all(ok(a, b) for a, b in zip(p[:-1], surf)):   # 多出的尾字母保留（pollute+ant, vindicta+ive）；尾 u ← y/v 时按词表定（jeopardu+ize → jeopard+ize）
        if p[-1] != 'u': return dn(p[:-1]) + p[-1]
        for _c in 'yvu':
            if dn(p[:-1]) + _c in BASEWORDS or ecdict_gloss(dn(p[:-1]) + _c): return dn(p[:-1]) + _c
        return dn(p[:-1]) + 'u'
    return p

@__import__('functools').lru_cache(maxsize=None)
def af_parts(et, word):
    """Wiktionary 自己的构词模板 {{af|en|A|B}} / {{compound|en|A|B}} / {{prefix|suffix|confix|blend of|en|A|B}} 的成分列表。"""
    out = []
    _lists = []   # 候选成分列表（每个为 args 列表），依次尝试
    for m in re.finditer(r'\{\{(?:m|der|bor|inh|lbor|uder)\|en\|[a-z-]+\|([a-z]+)(?:\|[^{}]*)?\}\}\s*\+\s*\{\{(?:af|suffix)\|en\|(-[a-z]+)(?:<[^>|]*>)?(?:\|[^{}]*)?\}\}', et):   # {{m|la|vindicta}} + {{af|en|-ive}}
        _lists.append([m.group(1), m.group(2)])
    for m in re.finditer(r'(?<![a-z])(?:af|kompound|konfix|prefix|suffix|suf|pre|con|kom|surf|blend of|blend|affix)(?:<[^>|]*>)?(?:\|en)?\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}', et):   # et 已归一化 c→k；允许一层嵌套 {{…}}
        _lists.append(_split_args(m.group(1)))   # 按层切分（嵌套 {{m|la||pedestri-}} 内的 | 不切）
    _px = lambda q: re.escape(strip_acc(q)).replace('u', '[uy]').replace('i', '[iy]')   # 词源文本归一化 u←v/y, i←y：匹配时放宽
    def _pat_for(p, i_, parts):
        if p in PFORMS and p.endswith('n') and i_ < len(parts) - 1 and parts[i_ + 1][:1] in 'pbm': return _px(p[:-1]) + '[mn]'   # 同化 im-/il-/ir-
        _lat = next((t for t in ('us', 'um', 'is', 'os', 'a') if p.endswith(t) and len(p) - len(t) >= 3 and i_ < len(parts) - 1), '')   # 拉丁屈折尾可省（vindicta+ive, subterraneus+an）
        if _lat: return _px(p[:-len(_lat)]) + '(?:' + _lat[-1] + ')?'
        if p.endswith('le'): return _px(p[:-2]) + '[ei]?l'
        return _px(p) if not p.endswith('e') else _px(p[:-1]) + '[ei]?'   # 尾 e 脱落或变 i（available+ity→availabil）
    for args in _lists:
        _hints = {}
        if all(re.fullmatch(r'[a-z-]+', a) for a in args) and len(args) == 2: _variants = [[a.strip('-') for a in args]]
        else:
          _hints = {re.sub(r'<.*', '', a).strip().strip('-'): re.sub(r'[^a-z ]', ' ', a[a.index('<'):]).strip() for a in args if '<' in a}
          _strip = lambda a: re.sub(r'\{\{[^{}]*\}\}', '', re.sub(r'<.*', '', a)).strip()   # 去掉嵌套模板（<ng:… {{m|la|…}}>）与 <…> 注释
          _stem = lambda a: (re.findall(r'\{\{m\|[a-z]+\|[^{}|]*\|([^{}|]+)\}\}', a) or [''])[0].strip('-') or _strip(a)   # <ng:oblique stem {{m|la||pedestri-}}> → pedestri
          def _mk(args_):
            args_ = [q.strip() for a in args_ for q in (a.split() if '=' not in a and '<' not in a else [a])]   # em- -en → em- / -en（带 = 的注释参数不拆）
            ps = [_strip(a) for a in args_ if '=' not in a and a and not a.startswith('<') and re.fullmatch(r"(?:[a-z]{2,5}:)?[a-z'\- ]+", _strip(a) or '-')]
            ps = [re.sub(r'^[a-z]{2,5}:', '', p) for p in ps]
            ps = [q.strip("-") for p in ps for q in p.split()]   # {{affix|en|bold|em- -en}} → em, bold, en
            pre_s = [_strip(a) for a in args_ if _strip(a).endswith('-')]; suf_s = [_strip(a) for a in args_ if _strip(a).startswith('-')]
            if pre_s or suf_s:   # 重排：前缀(们) → 词基 → 后缀(们)
                ps = [x.strip('-') for x in pre_s] + [b for b in ps if b not in [x.strip('-') for x in pre_s + suf_s]] + [x.strip('-') for x in suf_s]
            return [p for p in ps if p]
          _variants = [_mk(args)]
          if any('{{m|' in a for a in args): _variants.append(_mk([_stem(a) if '{{m|' in a else a for a in args]))   # 模板给出斜格词干时用词干匹配（pedestri+an）
        _orig = re.sub(r'[^A-Za-z]', '', word).lower()
        _norm = strip_acc(_orig)
        for parts in _variants:
            if len(parts) < 2: continue
            _joined = ''.join(parts)
            _pat = ''.join('(' + _pat_for(p, i_, parts) + ')' for i_, p in enumerate(parts))
            _hoff = 0
            if _norm.startswith('h') and not parts[0].startswith('h'): _hoff = 1   # 希腊语词首 h 在拉丁化中脱落（hedonist ← edonē + ist）
            _nn = _norm[_hoff:]
            _m = re.fullmatch(_pat, _nn)   # 允许成分尾 e 脱落（pollute+ant）
            _al = _align(strip_acc(_joined), _nn) if not _m else None   # 编辑距离 ≤1 的对齐（pedester+an → pedestrian）
            if not (_m or _al is not None or (len(_joined) == len(_nn) and sum(a != b for a, b in zip(strip_acc(_joined), _nn)) <= 1)): continue   # 或 1 处元音变化（stable+ise→stabilise）
            _spans = [(_a + _hoff, _b + _hoff) for _a, _b in (_m.span(i + 1) for i in range(len(parts)))] if _m else []
            if not _spans and _al is not None:
                _pos = 0; _starts = []
                for p in parts: _starts.append(_pos); _pos += len(p)
                _starts.append(len(_joined))
                _xs = [_al[x] for x in _starts]
                if any(b <= a for a, b in zip(_xs, _xs[1:])): continue
                _spans = [(_xs[i] + _hoff, _xs[i + 1] + _hoff) for i in range(len(parts))]
            if not _spans: _spans = [(0, len(parts[0])), (len(parts[0]), len(_orig))]
            out.append([(_orig[a:b], _restore(p, _orig[a:b]), _hints.get(p, '')) for (a, b), p in zip(_spans, parts)])   # (原词拼写片段, 词条成分, 模板提示)
            break

    return out

def _split_args(txt):
    out, cur, d = [], '', 0
    for k, ch in enumerate(txt):
        if txt.startswith('{{', k) or txt.startswith('[[', k): d += 1; cur += txt[k:k + 2]; continue
        if txt.startswith('}}', k) or txt.startswith(']]', k): d -= 1; cur += txt[k:k + 2]; continue
        if ch == '|' and d == 0: out.append(cur); cur = ''; continue
        cur += ch
    out.append(cur)
    return [a.strip() for a in out]

def _align(joined, nn):
    """joined（模板成分串）与 nn（词）编辑距离 ≤1 时，返回各字符起点映射：用于按成分长度切出词内片段（belligerent+ence → belligerence，difflib 的最长公共块会误配）。"""
    n, m = len(joined), len(nn)
    D = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1): D[i][0] = i
    for j in range(m + 1): D[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i][j] = min(D[i - 1][j] + 1, D[i][j - 1] + 1, D[i - 1][j - 1] + (joined[i - 1] != nn[j - 1]))
    if D[n][m] > 1: return None
    st, i, j = {}, n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and D[i][j] == D[i - 1][j - 1] + (joined[i - 1] != nn[j - 1]): st[i - 1] = j - 1; i -= 1; j -= 1
        elif i > 0 and D[i][j] == D[i - 1][j] + 1: st[i - 1] = j; i -= 1   # 模板多出的字母（belligerent 的 t）：映射到删除点
        else: j -= 1
    st[n] = m
    return st

def tokens_match_parts(toks, parts_list):
    """切分的实义成分（R/B/P 的文本，去掉连接元音与哑音 e）恰好等于某个模板分解"""
    texts = [t for t, e in toks if e not in ('dbl', 'mute', None) and e['kind'] in ('R', 'B', 'P')]
    joined = ''.join(texts)
    for parts in parts_list:
        p = [x[1] if isinstance(x, tuple) else x for x in parts]   # (拼写, 词条成分, 提示) → 词条成分
        p = [x for x in p if x not in SUFKEYS or x in BASEWORDS] or p   # 后缀成分不参与比对（canon+ical ↔ canon+ic+al）
        if len(p) == len(texts) and all(strip_acc(a) == strip_acc(b) or strip_acc(b).startswith(strip_acc(a)) and len(strip_acc(b)) - len(strip_acc(a)) <= 1
                                       or strip_acc(a).startswith(strip_acc(b)) and len(strip_acc(a)) - len(strip_acc(b)) <= 1 for a, b in zip(texts, p)):
            return True
        if ''.join(strip_acc(x) for x in p).replace('-', '') == joined and len(texts) >= 2:
            return True
    return False

PALT = '|'.join(re.escape(p) for p in sorted({strip_acc(p) for p in PFORMS if len(p) >= 2}, key=len, reverse=True))
_P2 = {'a','e','ab','ad','bi','co','de','di','ec','ef','em','en','ep','es','eu','ex','il','im','in','ir','ne','ob','oc','of','op','re','se','un','sub','sur','sus','col','com','con','kor','non','dis','mis','pre','pro','pra'}   # 证据匹配允许的真前缀（排除 pr+p/b/l 之类的切分辅助形）
PALT_EV = '|'.join(re.escape(p) for p in sorted({strip_acc(p) for p in PFORMS if len(p) >= 3 or p in _P2}, key=len, reverse=True))
_SENSE_BY_MEANING = {'di': ('二|双|两|偶', '二')}   # 词首 di- 在词义为"二/双"时取希腊语 di-(二) 而非 dis-(分离)
def _sense_fix(toks, meaning, et=''):
    if toks and isinstance(toks[0][1], dict) and toks[0][1]['kind'] == 'P' and re.search(r'alpha priuatiue|priuatiue alpha|negatiue alpha', et):   # Wiktionary 明示否定前缀（amnesia ← a- 不 + mnesia）
        alt = [e for e in FORMS.get(toks[0][0], []) if e['kind'] == 'P' and e.get('neg')]
        if alt: return [(toks[0][0], alt[0])] + toks[1:]
    if toks and isinstance(toks[0][1], dict) and toks[0][1]['kind'] == 'P' and toks[0][1]['key'] in _SENSE_BY_MEANING:
        pat, gloss = _SENSE_BY_MEANING[toks[0][1]['key']]
        alt = [e for e in FORMS.get(toks[0][1]['key'], []) if e['kind'] == 'R' and gloss in e['gloss']]
        if alt and re.search(pat, meaning): return [(toks[0][0], alt[0])] + toks[1:]
    return toks

_HINTS = {'two': '二', 'three': '三', 'double': '双', 'not': '不', 'negative': '不', 'negation': '不', 'again': '再', 'back': '回', 'apart': '分离', 'bad': '坏', 'wrong': '错', 'into': '向内', 'within': '向内'}
_LAT_TAILS = ('ia', 'ion', 'ie', 'uus', 'a', 'us', 'um', 'is', 'e', 'o', 'em')
def _resolve(p, et='', word=''):
    """模板成分不是词条时尝试再拆：先剥拉丁/希腊屈折尾（词干须为词条），再用 segment() 全切分。返回 token 列表或 None。"""
    for t in _LAT_TAILS:
        if p.endswith(t) and len(p) - len(t) >= 3:
            stem = p[:-len(t)]
            ents = [e for e in FORMS.get(stem, []) if e['kind'] in ('R', 'P')]
            if stem in BASEWORDS: ents = ents + [bw_entry(stem)]
            if ents:
                e0 = min(ents, key=lambda e: (0 if e['kind'] == 'R' else 1, len(e['gloss'].split('/'))))
                toks = [(stem, e0)]
                if len(t) >= 2 and t in SUFKEYS and any(x['kind'] == 'S' for x in FORMS.get(t, [])): toks.append((t, [x for x in FORMS[t] if x['kind'] == 'S'][0]))   # 单字母拉丁尾（vindict-a）不是英语后缀
                return toks
    _t = next((t for t in _LAT_TAILS if p.endswith(t) and len(p) - len(t) >= 4), '')   # 拉丁屈折尾不带入英语（subterraneus+an → sub+terr+ane）
    if _t: p = p[:-len(_t)]
    cands = segment(p)
    if not cands: return None
    best = max(cands, key=lambda tk: score(tk, et, '', word or p))
    if all(isinstance(e, dict) and e['kind'] in ('R', 'B', 'P', 'S') for _, e in best) and any(e['kind'] in ('R', 'B') for _, e in best) and sum(1 for _, e in best if e['kind'] in ('R', 'B')) >= 1:
        return best
    return None

def _merge_suf(toks):
    """相邻后缀若拼接串是整体后缀词条则合并（ane+an → anean，ic+al → ical）。"""
    out = []
    for t, e in toks:
        if out and isinstance(out[-1][1], dict) and isinstance(e, dict) and out[-1][1]['kind'] == e['kind'] == 'S' and (out[-1][0] + t) in SUFKEYS:
            ents = [x for x in FORMS[out[-1][0] + t] if x['kind'] == 'S']
            if ents: out[-1] = (out[-1][0] + t, ents[0]); continue
        out.append((t, e))
    return out

def af_toks(parts, meaning='', et='', word=''):
    """把 Wiktionary 模板成分列表转成 token 列表（每个成分查 P/R/S/B 词条），全部可解析才返回。"""
    toks = []
    _neg = neg_like(meaning)
    if any(re.search(r'plural', (x[2] if isinstance(x, tuple) and len(x) > 2 else '')) for x in parts): return None   # 拉丁复数标记（dat+a）交给屈折形机制
    for i, (surf, p, hint) in enumerate([(x, x, '') if isinstance(x, str) else (x + ('',))[:3] for x in parts]):
        cands_p = [e for e in FORMS.get(p, []) if e['kind'] in ('P', 'R', 'S')]
        pref = {'P': 0, 'R': 1, 'S': 2} if i == 0 else ({'S': 0, 'R': 1, 'P': 2} if i == len(parts) - 1 else {'R': 0, 'S': 1, 'P': 2})   # 词尾成分优先按后缀（fatten = fat + en(动词后缀)）
        if p in BASEWORDS and not (i == len(parts) - 1 and any(e['kind'] == 'S' for e in cands_p)):
            cands_p = cands_p + [bw_entry(p)]
            pref = dict(pref, B=0 if i < len(parts) - 1 else 1)
        if not cands_p:
            if p in BINF: cands_p = [dict(bw_entry(BINF[p]), gloss=ecdict_gloss_v(BINF[p]) or BASEWORDS[BINF[p]], text=p)]
            else:
                g = ecdict_gloss(p)   # Wiktionary 明确拆出的成分即使不在基础词表也接受（kindle, whelm）
                if g and _JUNK_GLOSS.search(g): g = ''   # hove 的过去式 → 不是基础词，交给 _resolve
                if g: cands_p = [{'kind': 'B', 'key': p, 'gloss': g, 'forms': [p], 'src': [], 'src_n': [], 'pos': ''}]
                else:
                    sub = _resolve(p, et, word)   # 拉丁/希腊成分再拆（algesia → alges+ia，vindicta → vindict，subterraneus → sub+terr+ane+us）
                    if not sub: return None
                    toks.extend(sub); continue
        _hk = [v for k, v in _HINTS.items() if k in hint]   # <id:two> → 二
        _hs = any(k in hint for k in ('nominal', 'uerb', 'adjektival', 'noun', 'verb', 'adjective'))
        _wp = word_pos(meaning)
        e = min(cands_p, key=lambda e: (0 if (not _hk or any(v in e['gloss'] for v in _hk)) else 1, 0 if (not _hs or e['kind'] == 'S') else 1,
                                         1 if (e['kind'] == 'S' and _wp and e.get('pos') in ('n', 'a', 'v') and e['pos'] != _wp and e['key'] in DUAL_POS) else 0, pref.get(e['kind'], 3),
                                         1 if (e['kind'] == 'P' and bool(e.get('neg')) != _neg) else 0))   # in-(不)/in-(向内) 按词义取舍；<id:two> 等提示选义项
        _lemma = _restore(p, surf)
        _cp = len(__import__('os').path.commonprefix([_lemma, surf]))
        toks.append((_lemma if (_lemma != surf and _cp >= len(surf) - 2 and len(_lemma) <= len(surf) + 1) else surf, e))   # 成分尾 e 脱落/变 i 时按词条原形显示（atmosphere+ic, available+ity）
    return _merge_suf(toks)

_ECDICT = {}
_ECDICT_V = {}
def ecdict_gloss(w):
    """按需加载 work/ecdict.csv，取首个中文义（≤8 字）。"""
    global _ECDICT
    if not _ECDICT:
        import csv, os
        _ECDICT['_loaded'] = 1
        path = str(WORK / 'ecdict.csv')
        if os.path.exists(path):
            for row in csv.reader(open(path, encoding='utf-8')):
                if len(row) < 4 or not re.fullmatch('[a-z]{2,}', row[0]): continue
                _tr = re.sub(r'<[^<>\n]{1,8}>', '', row[3]).replace('(使)', '使').replace('（使）', '使')   # 去 <口>/<美口>/<诗> 等语域标记（美口>碳水化合物）
                m = re.search(r'[\u4e00-\u9fff][^，；,;。\\\n()（）]*', _tr)
                if m and not (len(m.group(0)) >= 7 and not re.search(r'[的地者物性化和与或等及]', m.group(0))) and not re.search(r'[\[\]【】]', _tr[:m.end() + 2]) and not re.match(r'某种', m.group(0)): _ECDICT[row[0]] = re.sub(r'(?<=[\u4e00-\u9fff])(?:adv|adj|prep|pron|conj|num|art|a|n|v|d|vt|vi)\.?$', '', re.sub(r'^一[种个项位名句张条]', '', m.group(0)))[:8]   # 7 字以上无虚词/后缀的缩写释义（VICI 速度指示相干积分）不取
                mv = re.search(r'(?:^|\\n|\s)[vi]{1,2}\.\s*([^\n\\]*)', _tr)   # ecdict 的换行是字面 \\n
                if mv:
                    m2 = re.search(r'[\u4e00-\u9fff][^，；,;。\\\n()（）]*', mv.group(1))
                    if m2: _ECDICT_V[row[0]] = m2.group(0)[:8]
    return _ECDICT.get(w)

def ecdict_gloss_v(w):
    """ecdict 中动词义项的首个中文义（屈折基础词 tasted→尝，而非名词义 味道）；无动词义返回 None。"""
    if not _ECDICT: ecdict_gloss(w)
    if '/' in BASEWORDS.get(w, ''): return None   # basewords 中带 '/' 的是人工优选义（take → 拿/取），优先于 ecdict 动词义
    return _ECDICT_V.get(w)

ET_WORDS = {}
def not_near(et, e, surf=''):
    """词源文本中该前缀形式之后 40 字符内出现 not/without/lack（in- (“not”)）。"""
    f = strip_acc(surf or e['forms'][0])
    for m in re.finditer(r'(?<![a-z])' + re.escape(f) + r'(?![a-z])', et):
        if re.search(r'(?<![a-z])(?:not|without|lack)(?![a-z])', et[m.end():m.end() + 40]):
            return True
    return False

_EN_STOP = {'from','with','whenke','kognate','analogu','akin','see','der','uder','bor','inh','etumon','glossaru','nokap','partikiple','perfekt','aktiue','passiue','past','present','imperatiue','infinitiue','suffix','prefix','compound','blend','text','tree','root','latin','greek','fronkish','lang','name','nominatiue','genitiue','datiue','akkusatiue','ablatiue','singular','plural','masculine','feminine','neuter','form','forms','adjectiue','noun','uerb','aduerb','pronoun','preposition','numeral','partikle','definite','indefinite','compared','comparison','synonym','antonym','related','terms','etymology','inherited','borrowed','derived','_learned','semi','also','spelled','meaning','sense','language','word','via','through','into','probably','likely','perhaps','originally','lit','literally','old','middle','modern','late','early','classical','medieual','uulgar','provincial','dialect'}
def et_words(et):
    ws = ET_WORDS.get(et)
    if ws is None:
        ws = set(re.findall(r'(?<![a-z-])[a-z]{4,}(?![a-z-])', re.sub(r'\[\[[^\[\]]*\]\]', '', re.sub(r'\{\{(?:glossaru|etudate|etumon|etmline|root|cat|c| senses| der4 | lbl| label| q| qual| ipa)\|[^{}]*\}\}|\|\|[^{}|]*|\|(?:t|gloss|tr|pos|lit|nodot|q|qual|id\d*|note|cot\d*)=[^{}|]*', '', et)))) - _EN_STOP   # 去维基链接（on analogu of [[suntaktik]]）; ET_WORDS[et] = ws   # 去掉模板内英文释义/语法标签（active → aktiue 不是词源词）与英文功能词   # 带连字符的是词缀提及，不算词
    return ws

def et_word_is_self(surf, word):
    """surf 整词出现，但只出现在英语词自身（或其派生词）内部 → 不算"""
    wn = strip_acc(word)
    return bool(wn) and (wn == surf or wn.startswith(surf) and len(wn) - len(surf) <= 3 or surf.startswith(wn) and len(surf) - len(wn) <= 3)

def evidenced(entry, et, word='', surf=''):
    """证据等级：2=源形式出现（≥5字符可在词首；4字符须整词；或与文中词共享前5字符=屈折变体；或词内片段本身整词出现 acid+-ic）；
    1=词根 key（归一后≥4字符）在别处出现；0=无。"""
    key = entry['key']; key_n = strip_acc(key); word_n = strip_acc(word)
    short = len(key) <= 3
    variant = False
    if entry['kind'] == 'B':
        if re.search(r'(?<![a-z-])' + re.escape(key_n) + '(?![a-z])', et): return 2
        if surf and len(key_n) >= 4 and word_n.startswith(key_n) and PRODUCTIVE_RE.fullmatch(word_n[len(key_n):]): return 1   # 基础词 + 能产后缀（add+ition）；3 字母基础词（fur+ious）不給证据
        if surf and len(key_n) >= 5:   # pre+dispose ← predisposer：基础词连同其前已切出的前缀一起出现在词源文本中
            _k = strip_acc(surf); _pre = word_n[:word_n.find(_k)] if _k in word_n else ''
            if _pre and re.search(r'(?<![a-z])' + re.escape(_pre + key_n) + r'[a-z]', et): return 1.5   # 须是更长词源词的一部分（排除自身）
        return 0
    if len(surf) >= 4 and re.search(r'(?<![a-z-])' + re.escape(surf) + '(?![a-z])', et) and not et_word_is_self(surf, word) \
            and not re.search(r'\{\{(?:suffix|suf|af)\|en\|[^}]*\|' + re.escape(surf) + r'\}\}', et):   # 仅作为后缀模板成分出现 → 不算词根证据
        return 2
    words = et_words(et)
    for s in entry['src_n']:
        if entry['kind'] == 'P' and len(s) >= 2 and re.search(r'(?<![a-z-])' + re.escape(s) + r'(?:-|(?![a-z]))', et): return 2   # 前缀源形式短（dis-、in-）：整词或带连字符出现即算
        if len(s) < 4 or (short and len(s) < 4): continue
        _m6 = re.search(r'(?<![a-z])' + re.escape(s), et)
        _w6 = (re.match(r'[a-z]+', et[_m6.start():]) or [None, ''])[0] if _m6 else ''
        if len(s) >= 5 and ((_m6 and not (word_n and len(word_n) >= 4 and _w6.startswith(word_n) and _w6 != word_n and re.fullmatch(r'(?:i|e|y)?(?:s|es|d|ed|ing|ies|ie|e|r|er|y|ial|al|ous|ic|ly)', _w6[len(word_n):])))   # kalorie 中提到 Calorie 本词不算 calor 的证据
                            or re.search(r'(?<![a-z])(?:' + PALT_EV + r')' + re.escape(s), et)):   # re+pressus, kom+paktum：词源词带前缀
            return 2
        if re.search(r'(?<![a-z])' + re.escape(s) + '(?![a-z])', et):
            return 2
        if len(s) == 4 and re.search(r'(?<![a-z])[a-z]{2,}' + re.escape(s) + '(?![a-z])', et) and not any(ch in 'aeiou' for ch in s[1:3]):
            return 2
        if len(s) >= 5 and any(w[:5] == s[:5] and (w.startswith(s) or s.startswith(w) or len(__import__('os').path.commonprefix([w, s])) >= min(len(w), len(s)) - 2) for w in words):
            variant = True
        # 希腊/拉丁复合词尾：monologos = mono(P) + logos
        if len(s) >= 5 and any(w.endswith(s) and len(w) - len(s) >= 3 and w[:-len(s)] in PFORMS for w in words):
            return 1.5
        # 拉丁复合词内嵌词干：dispello ← pellere，sekludo ← kludere，deriuatus ← deriuare（词干 + o/us/um/io 等屈折尾）
        stem = s[:-3] if len(s) >= 5 and s.endswith(('ere', 'are', 'ire')) else (s[:-1] if len(s) >= 6 and s.endswith('o') else (s[:-2] if len(s) >= 5 and len(s) >= 8 and s.endswith(('is', 'em', 'es', 'ae', 'am', 'as')) or len(s) >= 5 and s.endswith(('us', 'um')) else (s[:-1] if len(s) >= 5 and s.endswith(('a', 'e')) else '')))   # 分词/名词主格 tensus→tens, tempus→temp
        # 词干 + 元音起始的拉丁屈折尾（lig+o、voc+atio、stern+o）
        _INF = r'(?:' + '|'.join(sorted(['idus','o','a','e','i','u','us','um','is','em','es','ae','am','as','at','it','ut','io','ia','ie','oris','atis','atus','atum','ata','atio','atis','itis','itus','itum','ita','ere','are','ire','ari','eri','uri','undus','bundus','bilis','ilis','ivus','osus','entus','ans','ens','urus','eoris','eor','issus','essus','pressus','issima','issimum','issimam','issimus','entia','antia','itia','entiam','antiam','undam','unda','arium','aria','arius','alis','aris','osa','andus','enda','endum','eris','erunt','ebat','atur','etur','itur','untur','tionem','sionem','sio','tio','tus','ta','tum','tsum','msum','sum','ens','ensis','ensis','ianus','iana','ianum','iens','ientis','icus','ica','icum','ice','ikos','ikē','izein','isma','ismos','imos','ima','imon','ikos','eios','eos','on','os','ou','ainos','ainē','odos','odos','ia','ium','eum','uum','entarius','entaria','entarium','arius','aris','alibus','aribus','alium','alis','ellus','aster','astrum','culum','cula','bulum','bula','io','ionis','ionem','iens','ientis','ientia','ienta','eius','ius'])) + r')$'   # 拉丁/希腊屈折尾，须到词尾（terr+aneus ✗）
        pat = (re.compile(re.escape(stem) + r'([aeiou][a-z]{0,3})') if stem[-1] in 'aeiou' else re.compile(re.escape(stem) + '(?:' + re.escape(stem[-1]) + r')?([aeiou][a-z]{0,3})')) if stem else None   # luk+idatus, prem+pressus(双写)：词干 + 元音起始屈折尾（≤4 字母）
        if stem and 'a' in stem: pat = re.compile('(?:' + pat.pattern + '|' + re.escape(stem.replace('a', 'i')) + r'([aeiou][a-z]{0,3}))')   # muni+fik+us ← fakere
        for w in (words if len(stem) >= 3 else []):
            m = pat.search(w)
            _tl = m.group(1) or '' if m else ''
            if not (m and len(w) > len(stem) and w != word_n and len(_tl) <= 4): continue   # 词干后须是元音起始屈折尾：≤2 字母或已知屈折尾（flu+idus, diu+agor 不算）；≥4 字母词干可带 ≤4 字母复合尾（sign+ifik+are）   # 词干后须是元音起始屈折尾：≤4 字母（sign+ifik+are, flu+idus）或已知长尾（sed+entarius）
            _pre = w[:m.start()]
            if _pre and not (len(_pre) >= 3 or re.fullmatch(PALT_EV, _pre)): continue   # pl+akidus、ef+fikax：前面须是真前缀或 ≥3 字母（排除 2 字母切分辅助形巧合）
            return (2 if len(stem) >= 4 else 1.5) if re.fullmatch(_INF, _tl) or len(_tl) <= 2 else 1   # 尾是已知屈折尾 → 强证据；sign+ifik+are 类复合尾 → 弱证据（praeceden 中的 prec+eden 只得 1）
    if variant:
        return 1.5
    if len(key_n) >= 4 and any(w.startswith(key_n) and len(w) <= len(key_n) + 4 and w != word and not w.startswith(word) for w in words):
        return 1
    et2 = re.sub(r'-[a-z]+\}\}', '}}', et.replace(word_n, ' '))
    if len(key_n) >= 5 and not word.startswith(key_n) and key_n in et2:
        return 1
    # 4 字母 key 仅当出现在非英语基础词的词源词中（vict in konuiktus；排除 ent in equiualent）
    if len(key_n) == 4 and not word.startswith(key_n) and any(key_n in w and w not in BASEWORDS for w in et_words(et2)):
        return 1
    # 短词根的屈折/完成分词形式（vict, duct, script, quisit）出现在词源词内部（konuiktus）
    if len(key_n) <= 3 and any(len(strip_acc(f)) >= 4 and strip_acc(f)[-1] not in 'aeiou' and strip_acc(f) in et
                            and not word.startswith(strip_acc(f)) for f in entry['forms']):
        return 1
    return 0

# ---------- 切分：DP ----------
def prev_real(toks):
    for tk in reversed(toks):
        if tk[1] in ('dbl', 'mute', None): continue
        return tk[1]
    return None

def segment(word):
    """返回所有 (tokens) ；token = (text, entry|None)，None = 连接元音。"""
    w = re.sub(r'[^a-z]', '', word.lower())
    n = len(w)
    # state: (i, npre, nroot, nsuf, last_kind)
    paths = {(0, 0, 0, 0, 'start'): []}
    out = []
    agenda = [(0, 0, 0, 0, 'start', [])]
    while agenda:
        i, npre, nroot, nsuf, last, toks = agenda.pop()
        if i == n:
            if nroot >= 1:
                out.append(toks)
            continue
        # 词尾哑音 e (embrace, prejudice, recede)
        if i + 1 == n and w[i] == 'e' and last in ('R', 'S', 'link') and nroot >= 1:
            out.append(toks + [('e', 'mute')])
        for L in range(1, min(16, n - i) + 1):
            piece = w[i:i + L]
            ents = FORMS.get(piece)
            if piece not in BASEWORDS and piece in BINF: piece_b = BINF[piece]
            else: piece_b = piece
            if piece_b in BASEWORDS and not any(e['kind'] == 'S' for e in (ents or [])) \
                    and not (last in ('start', 'P') and any(e['kind'] == 'P' and len(piece_b) >= 4 for e in (ents or []))) \
                    and last in ('start', 'P', 'R') and nroot < MAXROOT and (toks or i + L < n) \
                    and (L >= 5
                         or (L == 4 and not (last == 'P' and isinstance(toks[-1][1], dict) and len(toks[-1][1]['forms'][0]) <= 2))
                         or (L == 3 and not toks and i + L < n and PRODUCTIVE_RE.fullmatch(w[i + L:]) and piece_b in BASEWORDS)   # joy+ous, art+ist, add+ition
                         or (L == 3 and toks and isinstance(toks[-1][1], dict) and (toks[-1][1]['kind'] in ('R', 'B') or len(toks[-1][1]['forms'][0]) >= 3))) \
                    and not (last == 'R' and i + L < n and w[i + L] in 'aeiou' and w[i + L - 1] not in 'aeiou'):   # 词首且本身是前缀词条（over/super/inter）→ 不按基础词处理
                agenda.append((i + L, npre, nroot + 1, nsuf, 'R', toks + [(piece, bw_entry(piece_b) if piece_b == piece else dict(bw_entry(piece_b), gloss=ecdict_gloss_v(piece_b) or BASEWORDS[piece_b], text=piece))]))   # 基础词（与词根词条并存时也作为候选）
            if L == 1:
                ents = [e for e in (ents or []) if e['kind'] == 'P' or (piece == 'y' and e['kind'] == 'S')]
                if piece == 'd' and toks and toks[-1][0].endswith('e'):   # -ate+d, -ize+d, -esce+d
                    ents += [e for e in FORMS.get('d', []) if e['kind'] == 'S']
            if ents:
                for e in ents:
                    if e['kind'] == 'P' and last in ('start', 'P') and npre < MAXPRE:
                        agenda.append((i + L, npre + 1, nroot, nsuf, 'P', toks + [(piece, e)]))
                    elif e['kind'] == 'R' and last in ('start', 'P', 'R', 'link') and nroot < MAXROOT:
                        agenda.append((i + L, npre, nroot + 1, nsuf, 'R', toks + [(piece, e)]))
                    elif e['kind'] == 'S' and last in ('R', 'S', 'link', 'dbl', 'B') and nroot >= 1 and nsuf < MAXSUF \
                            and not (prev_real(toks) is not None and prev_real(toks)['kind'] == 'S' and prev_real(toks)['key'] == e['key']):
                        agenda.append((i + L, npre, nroot, nsuf + 1, 'S', toks + [(piece, e)]))
            if last == 'R' and L == 1 and i + 1 < n and piece == w[i - 1] and piece not in 'aeiou':
                agenda.append((i + L, npre, nroot, nsuf, 'dbl', toks + [(piece, 'dbl')]))
            if last in ('R', 'S') and (nroot < MAXROOT or nsuf < MAXSUF) and L == 1 and piece in LINK:
                agenda.append((i + L, npre, nroot, nsuf, 'link', toks + [(piece, None)]))
    return out

def score(toks, et, meaning='', word=''):
    s = 0.0
    roots = [e for _, e in toks if e and e not in ('dbl', 'mute') and e['kind'] == 'R']
    wp = word_pos(meaning); neg = neg_like(meaning)
    for _i, (tk_t, e) in enumerate(toks):
        if e in ('dbl', 'mute'):
            s -= 1; continue
        if isinstance(e, dict) and e['kind'] == 'S' and tk_t in ('er', 'or', 'ist', 'ant', 'ee', 'ion', 'tion', 'sion', 'ation', 'ment', 'ness', 'ism', 'ity', 'ship', 'hood') \
                and _i + 1 < len(toks) and isinstance(toks[_i + 1][1], dict) and toks[_i + 1][1]['kind'] == 'S' and toks[_i + 1][0] in ('ize', 'ise', 'iz', 'ate', 'ify', 'fy', 'en', 'esce'):
            s -= 5   # 名词后缀后不能再接动词后缀（vap+er+ize ✗ → vapor+ize）
        if e is None:
            s -= 2.5; continue   # 无义连接元音（calor+i+e）：应劣于基础词/词缀解释
        if e['kind'] == 'S' and wp and e.get('pos') in ('n', 'a', 'v') and e['pos'] != wp and e['key'] in DUAL_POS: s -= 2
        _pr = prev_real(toks[:_i])
        if e['kind'] == 'S' and _pr is not None and _pr['kind'] == 'S':
            s -= 0.8   # 连续后缀略降权（ate+or+y ✗ → atory）
            _sj = ''
            for _t2, _e2 in reversed(toks[:_i + 1]):
                if isinstance(_e2, dict) and _e2['kind'] == 'S': _sj = _t2 + _sj
                else: break
            if len(_sj) > len(tk_t) and _sj in SUFKEYS: s -= 2   # it+y ✗ → ity；ic+al ✗ → ical（整体后缀优先）   # 同形后缀按词义词性取舍（furnish: -ish 动词）
        if e['kind'] == 'P' and prev_real(toks[:toks.index((tk_t, e))]) is not None and prev_real(toks[:toks.index((tk_t, e))])['kind'] == 'P':
            s -= 4 if len(tk_t) == 1 else 2.5
        if e['kind'] == 'P' and e.get('neg'):
            s += 2.5 if neg else -1.5
            if not_near(et, e, tk_t) and not af_parts(et, word): s += 6   # 有 Wiktionary 分解时不再给否定前缀补偿分（input ≠ in(不)+put）
        elif e['kind'] == 'P' and e['key'] in NEGKEYS and not_near(et, e, tk_t):
            s -= 6
        elif e['kind'] == 'P' and e['key'] in ('in', 'il', 'im', 'ir') and not e.get('neg') and wp == 'v':
            pass
        if e['kind'] == 'B':
            s += 10 if evidenced(e, et, word, tk_t) else -8
        elif e['kind'] == 'R':
            ev = evidenced(e, et, word, tk_t)
            fl = len(e['forms'][0])
            if ev >= 2: s += 12
            elif ev >= 1: s += 7
            elif ev: s += 3
            if e['key'] in SUFKEYS: s -= 5
            s += 0.02 * len(e['src_n']) + (-0.05 if ev else 0.05) * len(e['gloss'].split('/'))   # 有证据时取窄义项，无证据时取更常见（义项多）的词根
            s += 0.3 * sum(1 for _s in e['src_n'] if len(_s) >= 4 and re.search(r'(?<![a-z])' + re.escape(_s) + r'(?![a-z])', et))   # 源形式整词出现的义项优先（terra 整词 → 土地）
            s += 0.3 * sum(1 for _s in e['src_n'] if len(_s) >= 4 and re.search(r'(?<![a-z])(?:' + PALT_EV + r')?' + re.escape(_s), et))   # 源形式作词首（可带前缀）的义项优先于仅词干巧合者（sub+terra+neus ≠ terrere）
            if meaning and wp and any(ch in meaning for ch in e['gloss'] if ch not in '的地者物性化和与或等及/'): s += 0.4   # 义项字面与词义重合者微加（地磁的 → geo 地）
            if not ev:
                if fl <= 2: s -= 8
                elif fl == 3: s -= 3
            if fl <= 2: s -= 3
        elif e['kind'] == 'P':
            if e['src'] and any(len(f) >= 2 and re.search(r'(?<![a-z])' + re.escape(strip_acc(f)), et) for f in e['src']): s += 3
            if e['src'] and any(len(strip_acc(f)) >= 5 and re.search(r'(?<![a-z])' + re.escape(strip_acc(f)), et) for f in e['src']): s += 2   # monos 等完整希腊语源形式
            if len(e['forms'][0]) <= 2: s -= 1
        else:
            s += 1.6 + 0.2 * len(e["forms"][0])
            if wp and e.get('pos') and e['pos'] != wp:
                s -= 1.5
        s -= 0.5
    s -= 2 * (len(roots) - 1)       # 偏好单根
    s += 9 * base_hit(toks, et)
    return s

BASE = {}   # 第二遍：已证实词根分解的基础词（depress → depression）

def base_hit(toks, et):
    """切分前缀恰好构成词源文本中出现的、自身已证实的英语基础词（de+press+ion 中的 depress）。"""
    if not BASE: return False
    cum, hit = '', False
    for tk_t, e in toks:
        if e in ('dbl', 'mute'): continue
        if hit and (e is None or e['kind'] != 'S'): return False      # depress+ion 可以，abate+ment(R) 不行
        cum += tk_t
        if len(cum) >= 4 and cum in BASE and BASE[cum]['ev'] and cum in et_words(et):
            hit = True
    return hit

# ---------- 描述 ----------
def gloss_of(e, meaning=''):
    senses = e['gloss'].split('/')
    for sn in senses:
        if any(ch in meaning for ch in sn if '\u4e00' <= ch <= '\u9fff'):
            return sn
    return senses[0]

def clean_mean(meaning):
    mean = re.sub(r'\[[^\]]*\]|\([^)]*\)|（[^）]*）', '', meaning)   # 去掉 [常pl.] (pl.) 等括注
    mean = re.split(r'\s+[a-z]{1,3}\.\s|\s+[a-z]{1,3}\.$', re.sub(r'^[^\u4e00-\u9fff]*', '', mean))[0].split('，')[0].split('；')[0].strip()   # 再截到下一个词性标记
    mean = re.sub(r'\(.*?\)|（.*?）', '', mean).strip()
    return re.sub(r'[()（）]', '', mean).strip()

def describe(toks, meaning):
    toks = [x for x in toks if x[1] not in ('dbl', 'mute')]
    pre = [e for _, e in toks if e and e['kind'] == 'P']
    roots = [e for _, e in toks if e and e['kind'] in ('R', 'B')]
    sufs = [e for _, e in toks if e and e['kind'] == 'S']
    parts = [f"{t} ({gloss_of(e, meaning)})" for t, e in toks if e and e['kind'] != 'S']
    for _, e in [x for x in toks if x[1] and x[1]['kind'] == 'S']:
        parts.append(f"{e['key']} ({e['gloss']})")
    core = ''.join(gloss_of(e, meaning) for e in pre) + ''.join(gloss_of(e, meaning) for e in roots)
    core = re.sub(r'的$', '', core)
    tail = sufs[-1]['tail'] if sufs else ''
    if sufs and tail.startswith('使') and core.startswith('使'): core = core[1:]   # em(使)+bold+en(使{X}) → 使大胆，不重复"使使" 
    mid = tail.replace('{X}', core) if tail else core
    return ' + '.join(parts) + ' → ' + mid + ' → ' + clean_mean(meaning)

def analyze(word, meaning, et):
    if '-' in word and not word.startswith('-') and not word.endswith('-'):
        parts_ = [p for p in word.split('-') if p]
        subs = [analyze(p, meaning, et) for p in parts_]
        if all(subs):
            toks = []
            for i, sb in enumerate(subs):
                toks += sb['toks'] + [('-', None)]
            toks = toks[:-1]
            return dict(word=word, desc=describe(toks, meaning), ev=all(x['ev'] for x in subs), n=1,
                        parts=[p for sb in subs for p in sb['parts']], toks=toks)
        word = word.replace('-', '')
    cands = segment(word)
    wikt_af = af_parts(et, word)
    af_cands = [t for t in (af_toks(p, meaning, et, word) for p in wikt_af) if t]   # Wiktionary 自己的构词分解 → 直接构造切分，作为强先验
    if not cands and not af_cands:
        return None
    _bs = -1e9 if not cands else max(score(t, et, meaning, word) for t in cands)
    best = max(enumerate(cands), key=lambda _p: (score(_p[1], et, meaning, word), -_p[0]))[1] if cands else None   # 平分时取词条表顺序靠前者（pet 寻求 先于 叶）
    for _t in af_cands:
        if score(_t, et, meaning, word) + 15 > _bs:   # Wiktionary 分解优先于自动切分
            best, _bs = _t, score(_t, et, meaning, word) + 8
    best = _sense_fix(best, meaning, et)
    roots = [e for _, e in best if e and e not in ('dbl', 'mute') and e['kind'] in ('R', 'B')]
    _lv = [evidenced(e, et, word, tk_t) for tk_t, e in best if e and e not in ('dbl', 'mute') and e['kind'] in ('R', 'B')]
    if wikt_af and tokens_match_parts(best, wikt_af):
        _lv = [max(v, 2) for v in _lv]
    ev = (all(_lv) if et else False) or base_hit(best, et)
    if not _lv and et:   # 仅前缀+后缀、无词根的切分（sur+ly ✗）：前缀的源形式须出现在词源文本中
        ev = all(any(len(f) >= 2 and re.search(r'(?<![a-z])' + re.escape(strip_acc(f)), et) for f in e['src']) for _t, e in best if isinstance(e, dict) and e['kind'] == 'P') and any(isinstance(e, dict) and e['kind'] == 'P' for _t, e in best)
    evl = min(_lv) if _lv else 0
    return dict(word=word, desc=describe(best, meaning), ev=ev, evl=evl, n=len(cands), toks=best,
                parts=[(t, e['kind'], e['key']) for t, e in best if e and e not in ('dbl', 'mute')])

def main():
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    pat = sys.argv[2] if len(sys.argv) > 2 else ''
    g = json.load(open(W + '/gre_clean.json'))
    wikt = json.load(open(W + '/wikt_raw.json'))
    res, noseg, nostr, noev = [], Counter(), Counter(), []
    for e in g:
        word = e['word']
        if not re.fullmatch(r'[A-Za-z-]+', word):
            continue
        et = etym_text(wikt.get(word))
        a = analyze(word, e['meaning'], et)
        if not a:
            noseg[word] += 1; continue
        if not et:
            nostr[word] += 1
        elif not a['ev']:
            noev.append(word)
        a['meaning'] = e['meaning']; a['ipa'] = e.get('ipa', '')
        res.append(a)
    for _ in range(4):
        BASE.update({a['word']: a for a in res if a['ev']})
        for w_, a in list(BASE.items()):
            for sf in ('s', 'es', 'd', 'ed', 'ing', 'er', 'ly', 'ness', 'ment', 'ion', 'ition', 'ation'):
                BASE.setdefault(w_ + sf, a)
        changed = 0
        for a in res:
            if a['ev'] or a['word'] not in wikt: continue
            b = analyze(a['word'], a['meaning'], etym_text(wikt[a['word']]))
            if b and b['ev']:
                b['meaning'], b['ipa'] = a['meaning'], a['ipa']; a.update(b); changed += 1
        if not changed: break
    noev = [a['word'] for a in res if not a['ev'] and a['word'] in wikt and etym_text(wikt[a['word']])]
    tot = len(g)
    print(f'total {tot}  segmented {len(res)}  ({len(res)*100//tot}%)  unsegmented {len(noseg)}  no-wikt {len(nostr)}  wikt-but-no-evidence {len(noev)}')
    print(f'evidence-pass {sum(1 for a in res if a["ev"])}')
    json.dump(res, open(W + '/seg_out.json', 'w'), ensure_ascii=False, indent=0)
    json.dump({'noseg': noseg.most_common(), 'noev': noev, 'nowikt': list(nostr)}, open(W + '/seg_gaps.json', 'w'), ensure_ascii=False)
    evs = [a for a in res if a['ev']]
    print('\n=== 证据通过样卡 ===')
    if pat == 'random':
        import random; random.seed(7); sample = random.sample(evs, min(N, len(evs)))
    elif pat:
        sample = [a for a in evs if re.fullmatch(pat, a['word'])]
    else:
        sample = evs[:N]
    for a in sample:
        print(f"{a['word']:16} {a['ipa']:18} {a['desc']}   [{a['parts']}]")
    print('\n=== 有切分但证据未通过 ===')
    if pat and pat != 'random':
        for a in [a for a in res if not a['ev'] and re.fullmatch(pat, a['word'])]:
            print(f"{a['word']:16} {a['desc']}   [{a['parts']}]")
    elif not pat:
        for a in [a for a in res if not a['ev']][:15]:
            print(f"{a['word']:16} {a['desc']}   [{a['parts']}]")

if __name__ == '__main__':
    main()
