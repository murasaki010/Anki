#!/usr/bin/env python3
"""Batch-fetch English Wiktionary wikitext for all words (GRE + math + builtins).
Stores {word: wikitext or None} in work/gre/wikt_raw.json. Resumable.
"""
import json, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / 'work' / 'gre'
OUT = W / 'wikt_raw.json'
API = 'https://en.wiktionary.org/w/api.php'
UA = 'anki-deck-builder/1.0 (personal vocabulary deck; contact via wiktionary talk)'

def words():
    s = set()
    for e in json.load(open(W / 'gre_clean.json')):
        s.add(e['word'])
    for e in json.load(open(W / 'math_raw.json')):
        s.add(e['word'])
    for name in ('cambridge.json', 'hongbaoshu.json'):
        p = ROOT / 'site' / 'decks' / name
        if p.exists():
            for card in json.loads(p.read_text(encoding='utf-8')).get('cards', []):
                s.add(card['word'])
    # multiword / hyphenated: wiktionary keeps them as-is
    return sorted(s, key=str.lower)

def fetch(batch):
    """One request; follows API continuation (batchcomplete=false) until complete."""
    res = {}
    params = {
        'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main',
        'titles': '|'.join(batch), 'redirects': 1,
    }
    for _ in range(40):
        q = urllib.parse.urlencode({**params, 'format': 'json', 'formatversion': 2})
        req = urllib.request.Request(API + '?' + q, headers={'User-Agent': UA})
        data = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = json.load(r)
                break
            except Exception:
                time.sleep(2 * (attempt + 1))
        if data is None:
            return {b: None for b in batch}
        norm = {}
        for n in data.get('query', {}).get('normalized', []) + data.get('query', {}).get('redirects', []):
            norm[n['from']] = n['to']
        for p in data['query']['pages']:
            title = p['title']
            txt = None
            if not p.get('missing'):
                revs = p.get('revisions') or []
                if revs:
                    txt = revs[0]['slots']['main'].get('content')
            for b in batch:
                if norm.get(b, b).lower() == title.lower() or b.lower() == title.lower():
                    res[b] = txt
        if data.get('batchcomplete', True):
            break
        cont = data.get('continue', {})
        params.update(cont)
    for b in batch:
        res.setdefault(b, None)
    return res

def main():
    ws = words()
    done = json.load(open(OUT)) if OUT.exists() else {}
    done = {w: v for w, v in done.items() if v is not None}
    todo = [w for w in ws if w not in done]
    print(f'total {len(ws)} words, done {len(done)}, todo {len(todo)}', flush=True)
    batches = [todo[i:i + 12] for i in range(0, len(todo), 12)]
    t0 = time.time()
    with ThreadPoolExecutor(4) as ex:
        futs = [ex.submit(fetch, b) for b in batches]
        for i, f in enumerate(as_completed(futs), 1):
            done.update(f.result())
            if i % 10 == 0 or i == len(batches):
                json.dump(done, open(OUT, 'w'), ensure_ascii=False)
                print(f'{i}/{len(batches)} batches, {time.time()-t0:.0f}s', flush=True)
    json.dump(done, open(OUT, 'w'), ensure_ascii=False)
    miss = sum(1 for v in done.values() if v is None)
    print(f'finished: {len(done)} words, missing {miss}', flush=True)

if __name__ == '__main__':
    main()
