"""Turn entries_raw.json into clean GRE entries: word, ipa, pos, meaning.

Outputs gre_clean.json: [{word, section, page, ipa, ipa_src, meaning, book_ipa, raw, pos_missing}]
"""
import csv
import json
import re
from collections import Counter

from . import GRE_WORK

csv.field_size_limit(10**9)
HERE = str(GRE_WORK)

# Hand-verified corrections of OCR headwords.
FIX = {
    'egocentre': 'egocentric', 'Idiosyneratic': 'idiosyncratic', 'antiseptic.': 'antiseptic',
    'unadomned': 'unadorned', 'discomtited': 'discomfited', 'ofthand': 'offhand', 'divuige': 'divulge',
    'shortrange': 'short-range', 'camaraderle': 'camaraderie', 'disposabie': 'disposable', 'adnere': 'adhere',
    '：infuriate': 'infuriate', '0bviate': 'obviate', 'infiate': 'inflate', 'confiate': 'conflate', 'allenate': 'alienate',
    'iustrative': 'illustrative', 'modemnize': 'modernize', 'territying': 'terrifying', 'quasn': 'quash',
    'intormal': 'informal', 'diumnal': 'diurnal', 'omamental': 'ornamental', 'tranqui': 'tranquil', 'reaffir': 'reaffirm',
    '0ptimism': 'optimism', 'cuStodlan': 'custodian', 'Durgeon': 'burgeon', 'repudlation': 'repudiation',
    'cistortion': 'distortion', 'forlom': 'forlorn', 'Tancor': 'rancor', 'reCum': 'recur', 'nypothesis': 'hypothesis',
    'CXCeSS': 'excess', 'Drusqueness': 'brusqueness', 'TaucouS': 'raucous', 'avariclous': 'avaricious',
    'supertluous': 'superfluous', 'eXtraet': 'extract', 'wartant': 'warrant', 'oiligent': 'diligent', 'Draggart': 'braggart',
    'counterpant': 'counterpart', 'consont': 'consort', 'eamest': 'earnest', 'edity': 'edify', 'fortiy': 'fortify',
    'superticially': 'superficially', 'ilusory': 'illusory', 'concilatory': 'conciliatory', 'pertunctory': 'perfunctory',
    'enmily': 'enmity', 'solloquy': 'soliloquy', 'anaigesia': 'analgesia', 'occlude.': 'occlude', 'sacnlege': 'sacrilege',
    'Iunge': 'lunge', 'impaipable': 'impalpable', 'cismantle': 'dismantle', 'uitramundane': 'ultramundane', 'timnbre': 'timbre',
    'renearse': 'rehearse', 'assoclate': 'associate', 'paliate': 'palliate', 'anninilate': 'annihilate', 'iluminate': 'illuminate',
    'reincamate': 'reincarnate', 'uicerate': 'ulcerate', 'opague': 'opaque', 'steriize': 'sterilize', '00ze': 'ooze', 'Iurch': 'lurch',
    'retoucn': 'retouch', 'ianguish': 'languish', 'guack': 'quack', 'Iurk': 'lurk', 'fiial': 'filial', 'torrentia': 'torrential',
    'mantial': 'martial', 'fratemnal': 'fraternal', 'etemnal': 'eternal', 'vemnal': 'vernal', 'iliberal': 'illiberal',
    'whirpool': 'whirlpool', 'souiful': 'soulful', 'DaWi': 'bawl', 'dlagram': 'diagram', 'z00m': 'zoom', 'paralelism': 'parallelism',
    'patnotism': 'patriotism', 'acumnen': 'acumen', 'nasten': 'hasten', 'penicilin': 'penicillin', 'colision': 'collision',
    'bamn': 'barn', 'slattem': 'slattern', 'greenhom': 'greenhorn', 'timewom': 'timeworn', 'carewom': 'careworn',
    'adjoum': 'adjourn', 'moumn': 'mourn', 'tacitumn': 'taciturn', 'SpUT': 'spur', 'figneous': 'ligneous', 'aleaginous': 'oleaginous',
    '，deposit': 'deposit', '［ubricant': 'lubricant', 'disencnant': 'disenchant', 'refuigent': 'refulgent', 'cisgust': 'disgust',
    'glority': 'glorify', 'S099Y': 'soggy', 'Iuminary': 'luminary', 'compuisory': 'compulsory', 'awiy': 'awry', 'Iusty': 'lusty',
    'scury': 'scurvy', 'egoistic（al）': 'egoistic', 'cosy（cozy）': 'cosy', 'craw！': 'crawl', 'spraw！': 'sprawl', 'scraw！': 'scrawl',
    'SCOW！': 'scowl', 'yow！': 'yowl', 'siby！': 'sibyl', 'prow/': 'prowl', 'COre': 'core', 'espouSe': 'espouse', 'dual，': 'dual',
    'reVival': 'revival', 'suStain': 'sustain', 'SuCCOr': 'succor', 'SCOUT': 'scour', 'presS': 'press', 'posseSS': 'possess',
    'ViSCOUS': 'viscous', 'sonorouS': 'sonorous', 'suCCinct': 'succinct', 'OuSt': 'oust', 'narrOW': 'narrow', 'CoaX': 'coax',
    'anneX': 'annex', 'veX': 'vex', 'conVeX': 'convex', 'CuStomary': 'customary', 'WaVy': 'wavy', 'COZy': 'cozy', 'suStained': 'sustained',
    'VOid': 'void', 'SCud': 'scud', 'SWindle': 'swindle', 'rOe': 'roe', 'rOVe': 'rove', 'sCoff': 'scoff', 'SOCK': 'sock', 'tuSk': 'tusk',
    'sWill': 'swill', 'WOO': 'woo', 'SWoop': 'swoop', 'SCar': 'scar', 'SOur': 'sour', 'crasS': 'crass', 'receSS': 'recess',
    'aSSeSS': 'assess', 'prowesS': 'prowess', 'grosS': 'gross', 'toSS': 'toss', 'CauCUS': 'caucus', 'rUCKUS': 'ruckus',
    'OSSeOUS': 'osseous', 'scrumptiouS': 'scrumptious', 'vacuOuS': 'vacuous', 'COW': 'cow', 'avoW': 'avow', 'WaX': 'wax',
    'sWay': 'sway', 'SauCy': 'saucy', 'raSpy': 'raspy', 'Simile': 'simile',
    'ik': 'ilk', 'perl': 'peril', 'mul': 'mull', 'hom': 'horn', 'reaim': 'realm', 'barnier': 'barrier', 'iust': 'lust',
}

# Hand-written British IPA for compounds the dictionaries lack.
IPA_FIX = {
    'hot-tempered': 'ˌhɒtˈtempəd', 'sun-bronzed': 'ˈsʌnbrɒnzd', 'dumbbell-like': 'ˈdʌmbel laɪk', 'factorable': 'ˈfæktərəbl',
    'ill-repute': 'ɪl rɪˈpjuːt', 'far-reaching': 'ˌfɑːˈriːtʃɪŋ', 'nonthreatening': 'ˌnɒnˈθretnɪŋ', 'self-deprecation': 'ˌself deprɪˈkeɪʃn',
    'ill-paying': 'ɪl ˈpeɪɪŋ', 'awe-struck': 'ˈɔːstrʌk', 'unecological': 'ˌʌnˌiːkəˈlɒdʒɪkl', 'avocational': 'ˌeɪvəʊˈkeɪʃənl',
    'ill-will': 'ɪl ˈwɪl', 'self-procession': 'self prəˈseʃn', 'self-adulation': 'self ˌædjʊˈleɪʃn', 'world-beater': 'ˈwɜːldˌbiːtə',
    'spiritedness': 'ˈspɪrɪtɪdnəs', 'obliqueness': 'əˈbliːknəs', 'brusqueness': 'ˈbrʊsknəs', 'purposiveness': 'pəˈpəʊsɪvnəs',
    'piousness': 'ˈpaɪəsnəs', 'idiosyncracy': 'ˌɪdiəˈsɪŋkrəsi', 'off-key': 'ˌɒfˈkiː', 'negligibly': 'ˈneɡlɪdʒəbli',
    'reciprocally': 'rɪˈsɪprəkli', 'archetypally': 'ˌɑːkɪˈtaɪpəli', 'unliterary': 'ʌnˈlɪtərəri', 'impracticability': 'ɪmˌpræktɪkəˈbɪləti',
    'full-bodied': 'ˌfʊlˈbɒdid', 'well-groomed': 'ˌwelˈɡruːmd', 'even-tempered': 'ˌiːvənˈtempəd', 'star-crossed': 'ˈstɑːkrɒst',
    'recherche': 'rəˈʃɛəʃeɪ', 'passe': 'ˈpæseɪ', 'full-blown': 'ˌfʊlˈbləʊn', 'lackluster': 'ˈlæklʌstə', 'restiveness': 'ˈrestɪvnəs',
    'judiciousness': 'dʒuˈdɪʃəsnəs', 'unscrupulousness': 'ʌnˈskruːpjʊləsnəs', 'double-cross': 'ˌdʌblˈkrɒs', 'short-range': 'ˌʃɔːtˈreɪndʒ',
}
MEANING_FIX = {
    'untalented': 'adj. 没有天赋的', 'aboveboard': 'adj./adv. 光明正大的（地）', 'desert': 'v. 遗弃，离弃',
    'dissociate': 'v. 分离，游离，分裂', 'latch': 'n. 门闩；v. 用门闩闩上', 'congruity': 'n. 一致性，适合性；共同点', 'plough': 'n. 犁；v. 犁地', 'infant': 'n. 婴儿；初学者',
}

TAGS = r'(?:n|v|vt|vi|adj|adv|prep|conj|pron|num|int|interj|aux)'
POS_TAG = re.compile(r'(?<![A-Za-z])' + TAGS + r'(?:\.|：|:|，|,|(?=\s*[一-龥（/]))')

ZH_FIX = [
    (r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])', ''), (r'\s+(?=[，；。、）])', ''), (r'(?<=[（])\s+', ''),
    (r',(?=[\u4e00-\u9fff]|$)', '，'), (r';(?=[\u4e00-\u9fff]|$)', '；'), (r'⋯⋯|⋯|\.\.\.|…', '…'),
    (r'\((?=[\u4e00-\u9fff])', '（'), (r'(?<=[\u4e00-\u9fff])\)', '）'),
    (r'[〈《‹「]', '（'), (r'[〉》›」]', '）'), (r'•', '…'), (r'(?<=[一-龥])\+(?=[一-龥])', '一'), (r'(?<=[一-龥）])\s*\d+$', ''),
    (r'嬰', '婴'), (r'，。', '。'), (r'；；', '；'), (r'^；|；$', ''),
]
POS_FIX = [
    (r'(?<![A-Za-z])(adij|adji|adi|acj|adh|adj|ad)(?![A-Za-z])\.?', 'adj.'),
    (r'(?<![A-Za-z])(adwv|adw|adv)(?![A-Za-z])\.?', 'adv.'),
    (r'(?<![A-Za-z])(w|y|V|p|h)(\.|：|:|(?=[一-龥（/]))', 'v.'),
    (r'^(n|v|vt|vi|adj|adv|prep|conj|pron|num|int|aux)\s*[/／]\s*(n|v|vt|vi|adj|adv|prep|conj|pron|num)\.?', r'\1./\2.'),
    (r'^(n|v|vt|vi|adj|adv|prep|conj|pron|num|int|aux)(：|:)', r'\1.'),
    (r'(?<![A-Za-z])(n|v|vt|vi|adj|adv|prep|conj|pron|num|int|aux)(?![A-Za-z./：])(?=\.?\s*[一-龥（])', r'\1.'),
    (r'^adj\.?\s*[il1/|]+\s*l?ad[jv]\b\.?', 'adj./adv.'), (r'(?<![A-Za-z])(' + TAGS + r')\.?[：:](?=\s*[一-龥])', r'\1. '),
    (r'^(' + TAGS + r')\.[A-Za-z]{0,2}(?=(?:n|v|vt|vi|adj|adv)\.)', r'\1./'), (r'(' + TAGS + r'\.)；', r'\1 '), (r'\s+[A-Za-z]{1,4}[-一]+$', ''), (r'^(' + TAGS + r')[，,]\s*', r'\1. '), (r'^\.\s*', ''), (r'\s+', ' '),
]


def norm_word(w):
    w = w.strip().strip('.,，:：;；')
    if w in FIX:
        return FIX[w]
    if w.lower() in FIX:
        return FIX[w.lower()]
    if w.isupper() and len(w) > 1:
        w = w.lower()
    return w.lower() if not re.search(r'[A-Z]', w[1:]) else w


def split_def(raw):
    """Return list of (ipa, body) blocks; body starts with the POS tag."""
    raw = re.sub(r'[【\[]([一-龥]{1,4})[】\]]', '（\\1）', raw)
    raw = raw.replace('［常p.］', '（常 pl.）').replace('[常p.]', '（常 pl.）')
    raw = raw.replace('［', '[').replace('］', ']').replace('「', '[').replace('」', ']').replace('【', '[').replace('｝', ']').replace('〔', '[').replace('〕', ']')
    raw = re.sub(r'^[•·中\-—_*|/\\ ]+', '', raw)
    # opening bracket mis-read as L/D when a closing bracket follows within 25 chars
    end = r'(?:[\]」]|J(?=\s*' + TAGS + r'(?:\.|：|:|，|,|(?=\s*[一-龥])))|' + TAGS + r'(?:\.|：|:|，|,|(?=\s[一-龥])))'
    raw = re.sub(r'^([A-Z1｛i])(?=[^\[\]一-龥]{1,24}?' + end + ')', '[', raw)
    raw = re.sub(r'J(?=\s*' + TAGS + r'(?:\.|：|:|，|,|(?=\s*[一-龥])))', ']', raw)
    raw = re.sub(r'(?<=[一-龥）)\s])([A-Z1｛])(?=[^\[\]一-龥]{1,24}?[\]」])', '[', raw)
    # missing closing bracket: '[' + IPA + POS tag directly followed by Chinese
    if raw.startswith('[') and ']' not in raw:
        for m in re.finditer(r'(?:' + TAGS + r')(?:\.|：|:|，|,|(?=\s*[一-龥]))', raw):
            if re.match(r'\s*(?:[一-龥（]|$)', raw[m.end():]) and len(raw[1:m.start()].strip()) >= 2:
                raw = raw[:m.start()] + ']' + raw[m.start():]
                break
    blocks = []
    pos = 0
    while pos < len(raw):
        o = raw.find('[', pos)
        if o < 0:
            if raw[pos:].strip():
                blocks.append(('', raw[pos:].strip()))
            break
        pre = raw[pos:o].strip()
        if pre:
            blocks.append(('', pre))
        c = raw.find(']', o)
        if c < 0:
            blocks.append((raw[o + 1:].strip(), ''))
            break
        n = raw.find('[', c)
        body = raw[c + 1:(n if n >= 0 else len(raw))].strip()
        blocks.append((raw[o + 1:c].strip(), body))
        pos = n if n >= 0 else len(raw)
    return blocks


def clean_body(body):
    body = body.strip(' ;；')
    body = re.sub(r'(?<=[一-龥）])\.$', '', body)
    for a, b in ZH_FIX:
        body = re.sub(a, b, body)
    body = re.sub(r'(?<=[\u4e00-\u9fff）)])\s*(?=' + TAGS + r'\.)', '；', body)
    for a, b in POS_FIX:
        body = re.sub(a, b, body)
    body = re.sub(r'(?<=[\u4e00-\u9fff）)])\s*(?=' + TAGS + r'\.)', '；', body)
    return body.strip(' ;；')


def load_phonetics(words):
    ec = {}
    with open(HERE + '/../ecdict.csv') as f:
        for row in csv.DictReader(f):
            w = row['word'].lower()
            if w in words and row['phonetic']:
                ec.setdefault(w, row['phonetic'])
    uk = {}
    for line in open(HERE + '/../uk.txt'):
        w, ipa = line.rstrip('\n').split('\t')
        if w.lower() in words:
            uk.setdefault(w.lower(), ipa.strip('/'))
    return ec, uk


TR_EC = str.maketrans({'ә': 'ə', 'є': 'e', '^': 'ʌ', 'ˊ': 'ˈ', 'ɛ': 'e'})
TR_UK = str.maketrans({'ɐ': 'ə', 'ɹ': 'r', 'ɾ': 't', 'ˑ': 'ː'})
ALLOWED = set('æɑɒɔəɜɪʊʌeθðʃʒŋabdfghjklmnprstvwzɡːˈˌ()ˑ.iu')


def ipa_norm_ec(p):
    p = p.split(';')[0]
    p = re.sub(r',\s*-[^,]*$', '', p)
    p = p.translate(TR_EC)
    p = p.replace('ɒ:', 'ɔ:').replace(':', 'ː').replace('ɔ(?!ː)', 'ɒ')
    p = p.replace('əu', 'əʊ').replace('au', 'aʊ').replace('ai', 'aɪ').replace('oi', 'ɔɪ').replace('ou', 'əʊ')
    p = p.replace('iə', 'ɪə').replace('uə', 'ʊə').replace('ei', 'eɪ').replace('eə', 'eə')
    p = p.replace('i:', 'iː').replace('i', 'ɪ').replace('ɪː', 'iː').replace('u:', 'uː').replace('u', 'ʊ').replace('ʊː', 'uː').replace('c', 'k')
    p = p.replace('əː', 'ɜː').replace('ɡ', 'g')
    p = re.sub(r'([^ːˈˌ])ɪ$', r'\1i', p)
    p = re.sub(r'j(?![aeiouɔɑæəɜː])', 'ɪ', p)
    p = p.replace("'", 'ˈ').replace('.', 'ˌ').replace(',', 'ˌ').replace('ˌˌ', 'ˌ').replace(' ', '')
    p = re.sub(r'\((?!r\)|ə\))[^)]*\)', '', p)
    return p.strip('ˌ-')


def ipa_norm_uk(p):
    """uk.txt places stress marks before the stressed vowel; move them before the syllable onset."""
    p = re.sub(r'[\[\]/]', '', p).translate(TR_UK)
    p = p.replace('ɛ', 'e')
    vowels = 'aeiouæɑɒɔəɜɪʊ'
    onsets = {'pl', 'pr', 'bl', 'br', 'tr', 'dr', 'kl', 'kr', 'gl', 'gr', 'fl', 'fr', 'θr', 'ʃr', 'sp', 'st', 'sk', 'tw', 'kw', 'dw', 'gw', 'sw', 'pj', 'bj', 'tj', 'dj', 'kj', 'gj', 'vj', 'mj', 'nj', 'fj', 'hj', 'lj', 'sj', 'zj', 'sl', 'sm', 'sn', 'sf', 'skr', 'skw', 'spl', 'spr', 'str', 'scr', 'shr', 'θw'}
    out = []
    for ch in p:
        if ch in 'ˈˌ':
            k = len(out)
            run = ''
            while k > 0 and out[k - 1] not in vowels and out[k - 1] not in 'ˈˌː':
                run = out[k - 1] + run
                k -= 1
            if k > 0 and len(run) >= 2 and run[-2:] not in onsets:
                k += len(run) - 1  # keep all but the last onset consonant on the previous syllable
            elif k > 0 and len(run) >= 3 and run[-3:] not in onsets:
                k += len(run) - 2
            out.insert(k, ch)
        else:
            out.append(ch)
    p = ''.join(out)
    p = re.sub(r'([ˈˌ])(?=[ˈˌ])', '', p)
    p = re.sub(r'([ˈˌ])$', '', p)
    return p


def ipa_norm_book(p):
    p = p.strip(' .,;:\'"')
    p = p.replace('ou', 'əʊ').replace('au', 'aʊ').replace('ai', 'aɪ').replace('oi', 'ɔɪ').replace(':', 'ː').replace('iə', 'ɪə').replace('uə', 'ʊə').replace('ei', 'eɪ')
    return p


def ipa_ok(p):
    q = re.sub(r'aɪ|aʊ|eɪ|ɔɪ|əʊ|ɪə|ʊə|eə', '', p)
    return bool(p) and len(p) >= 3 and all(c in ALLOWED for c in p) and not re.search(r'[ɑɒɔəɜɪʊæei]{3,}', q) and not re.search(r'[ɑæʌɒɔəɜe][ɑæʌɒɔəɜe]', q) and p[0] not in '-ː'


def main():
    entries = json.load(open(HERE + '/entries_raw.json'))
    words = set()
    for e in entries:
        e['word2'] = norm_word(e['word'])
        words.add(e['word2'].lower())
    ec, uk = load_phonetics(words)
    out = []
    for e in entries:
        blocks = split_def(e['raw'])
        parts = []
        first_ipa = ''
        for ipa, body in blocks:
            if body:
                parts.append(clean_body(body))
            if ipa and not first_ipa:
                first_ipa = ipa
        w = e['word2']
        wl = w.lower()
        base = re.split(r'[/ （(]', wl)[0]
        parts_ = re.split(r'(-| )', wl)
        comp = ''.join(ipa_norm_ec(ec[p]) if p in ec else (ipa_norm_uk(uk[p]) if p in uk else None) or '\x00' for p in parts_)
        cands = [c for c in [
            (ipa_norm_ec(ec[wl]), 'ecdict') if wl in ec else None,
            (ipa_norm_ec(ec[base]), 'ecdict') if base in ec else None,
            (ipa_norm_uk(uk[wl]), 'uk') if wl in uk else None,
            (ipa_norm_uk(uk[base]), 'uk') if base in uk else None,
            (comp.replace('\x00', ''), 'compound') if len(parts_) > 1 and '\x00' not in comp else None,
            (ipa_norm_book(first_ipa), 'book')] if c]
        ipa, src = next(((c, s) for c, s in cands if ipa_ok(c)), cands[0] if cands else ('', ''))
        if w in IPA_FIX:
            ipa, src = IPA_FIX[w], 'manual'
        meaning = MEANING_FIX.get(w, '；'.join(p for p in parts if p))
        out.append({'word': w, 'section': e['section'], 'page': e['page'], 'ipa': ipa, 'ipa_src': src,
                    'meaning': meaning, 'book_ipa': first_ipa, 'raw': e['raw'],
                    'pos_missing': not bool(re.match(r'^' + TAGS + r'\.', meaning)) and w not in MEANING_FIX})
    json.dump(out, open(HERE + '/gre_clean.json', 'w'), ensure_ascii=False, indent=0)
    print('entries', len(out), Counter(o['ipa_src'] for o in out))
    for src in ('book', 'uk'):
        bad = [o for o in out if o['ipa_src'] == src]
        print(src, len(bad))
        for o in bad[:60 if src == 'book' else 25]:
            print(' ', o['word'], repr(o['ipa']), '|', o['book_ipa'], '| ecdict:', ec.get(o['word'].lower()))
    nom = [o for o in out if o['pos_missing']]
    print('meaning without pos start', len(nom))
    for o in nom:
        print(' ', o['word'], '|', o['meaning'][:60], '| raw:', o['raw'][:40])


if __name__ == '__main__':
    main()
