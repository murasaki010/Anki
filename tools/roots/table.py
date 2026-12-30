"""词根表基础：登记前缀/后缀/词根，并按"英文表面形式"建索引（同形多义允许并存）。"""
ENTRIES = []

def _add(kind, key, gloss, forms, src='', **extra):
    ENTRIES.append(dict(kind=kind, key=key, gloss=gloss, forms=forms.split(), src=src.split(), **extra))

def P(key, gloss, forms, src, neg=False):
    _add('P', key, gloss, forms, src, neg=neg)

def S(key, gloss, forms, pos, tail):
    _add('S', key, gloss, forms, pos=pos, tail=tail)

def R(key, gloss, forms, src):
    _add('R', key, gloss, forms, src)

# 表面形式 -> [entry]
FORMS = {}
def index():
    for e in ENTRIES:
        for f in e['forms']:
            FORMS.setdefault(f.lower(), []).append(e)
    return FORMS

def by_kind(kind):
    return [e for e in ENTRIES if e['kind'] == kind]
