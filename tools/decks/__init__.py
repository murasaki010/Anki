"""Offline deck parsing, corpus enrichment, and per-book JSON deck compilation."""
from collections import OrderedDict
import json
from pathlib import Path
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
DECKS_DIR = ROOT / 'decks'
WORK_DIR = ROOT / 'work'
GRE_WORK = WORK_DIR / 'gre'
SITE_DECKS = ROOT / 'site' / 'decks'
DATA_DIR = ROOT / 'tools' / 'data'

BOOK_FORMAT = 'yukar.anki.book.v2'
MANIFEST_FORMAT = 'yukar.anki.manifest.v2'


def load_shared_usage() -> dict[str, list[list[str]]]:
    path = DATA_DIR / 'usage.txt'
    if not path.exists():
        return {}
    out: dict[str, list[list[str]]] = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or '|' not in line or '=' not in line:
            continue
        word, *pairs = line.split('|')
        out[word] = [p.split('=', 1) for p in pairs if '=' in p]
    return out


def _norm_key(word: str) -> str:
    return unicodedata.normalize('NFKC', word).strip().lower()


def _merge_text(existing: str, incoming: str, sep: str = '；') -> str:
    if not incoming or incoming in existing:
        return existing
    return incoming if not existing else f'{existing}{sep}{incoming}'


def rows_to_cards(rows: list, book_name: str, usage_map: dict[str, list[list[str]]] | None = None) -> list[dict]:
    """Convert raw deck tuples into deduplicated Card dicts with `unit: list[str]`."""
    usage = usage_map if usage_map is not None else load_shared_usage()
    prefix = f'{book_name} · '
    cards_map: OrderedDict[str, dict] = OrderedDict()

    for row in rows:
        word, meaning, raw_unit, pos, memory, examples, ipa, *rest = row
        unit_list = raw_unit if isinstance(raw_unit, list) else [raw_unit]
        cleaned_units = [
            (u[len(prefix):] if u.startswith(prefix) else u).strip() or '未分单元'
            for u in unit_list
        ]
        patterns = rest[0] if rest and rest[0] else usage.get(word)
        k = _norm_key(word)
        if k not in cards_map:
            card: dict = {
                'word': word.strip(),
                'meaning': meaning.strip(),
                'unit': list(dict.fromkeys(cleaned_units)),
                'pos': pos or '',
                'ipa': ipa or '',
                'memory': memory or '',
                'examples': examples or [],
                'due': 0,
                'interval': 0,
                'flag': False,
                'bug': False,
            }
            if patterns:
                card['patterns'] = patterns
            cards_map[k] = card
        else:
            card = cards_map[k]
            for u in cleaned_units:
                if u not in card['unit']:
                    card['unit'].append(u)
            card['meaning'] = _merge_text(card['meaning'], meaning.strip())
            if pos and pos not in card['pos']:
                card['pos'] = _merge_text(card['pos'], pos, ' / ')
            if ipa and ipa not in card['ipa']:
                card['ipa'] = _merge_text(card['ipa'], ipa, ' / ')
            if memory and memory not in card['memory']:
                card['memory'] = _merge_text(card['memory'], memory, '\n')
            for ex in (examples or []):
                if not any(e[0] == ex[0] for e in card['examples']):
                    card['examples'].append(ex)
            if patterns:
                existing_p = card.setdefault('patterns', [])
                for p in patterns:
                    if not any(ep[0] == p[0] for ep in existing_p):
                        existing_p.append(p)
    return list(cards_map.values())


def update_manifest_entry(book_id: str, book_name: str, language: str, cards: list[dict]) -> None:
    manifest_path = SITE_DECKS / 'manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    else:
        manifest = {'format': MANIFEST_FORMAT, 'books': []}
    unit_count = len({u for c in cards for u in c['unit']})
    entry = {
        'id': book_id,
        'name': book_name,
        'language': language,
        'file': f'{book_id}.json',
        'cardCount': len(cards),
        'unitCount': unit_count,
    }
    books = manifest.setdefault('books', [])
    for i, item in enumerate(books):
        if item.get('id') == book_id:
            books[i] = entry
            break
    else:
        books.append(entry)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def write_book_json(
    book_id: str,
    book_name: str,
    language: str,
    rows: list,
    license_text: str = '',
) -> Path:
    """Write a single self-contained <book_id>.json and update manifest.json."""
    cards = rows_to_cards(rows, book_name)
    payload: dict = {
        'format': BOOK_FORMAT,
        'id': book_id,
        'name': book_name,
        'language': language,
        'cards': cards,
    }
    if license_text:
        payload['license'] = license_text
    SITE_DECKS.mkdir(parents=True, exist_ok=True)
    target = SITE_DECKS / f'{book_id}.json'
    target.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    update_manifest_entry(book_id, book_name, language, cards)
    return target
