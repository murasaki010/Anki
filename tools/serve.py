"""Local dev server serving site/ with direct PUT write-back for decks and progress.json."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
DECKS = SITE / 'decks'
SAFE_BOOK_RE = re.compile(r'^/decks/([a-z0-9-]+)\.json$')
PROGRESS_PATH = '/decks/progress.json'
BOOK_FORMAT = 'yukar.anki.book.v3'
PROGRESS_FORMAT = 'yukar.anki.progress.v1'


class AnkiRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    def end_headers(self):
        path_only = self.path.split('?', 1)[0]
        if path_only == PROGRESS_PATH or (
            SAFE_BOOK_RE.match(path_only) and path_only != '/decks/manifest.json'
        ):
            self.send_header('X-Anki-Writable', '1')
            self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self):
        path_only = self.path.split('?', 1)[0]
        if path_only == PROGRESS_PATH and not (DECKS / 'progress.json').exists():
            body = json.dumps({'format': PROGRESS_FORMAT, 'books': {}}, ensure_ascii=False).encode('utf-8') + b'\n'
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_PUT(self):
        path_only = self.path.split('?', 1)[0]
        if path_only == PROGRESS_PATH:
            self._handle_put_progress()
            return

        match = SAFE_BOOK_RE.match(path_only)
        if not match or match.group(1) == 'manifest':
            self.send_error(403, 'Only /decks/<book-id>.json or /decks/progress.json can be written')
            return
        self._handle_put_book(match.group(1))

    def _read_json_body(self, max_bytes: int):
        length = int(self.headers.get('Content-Length', '0'))
        if length <= 0 or length > max_bytes:
            self.send_error(413, 'Payload size invalid')
            return None
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode('utf-8'))
        except Exception as exc:
            self.send_error(400, f'Invalid JSON: {exc}')
            return None

    def _handle_put_progress(self):
        data = self._read_json_body(10_000_000)
        if data is None:
            return
        if data.get('format') != PROGRESS_FORMAT or not isinstance(data.get('books'), dict):
            self.send_error(400, f'Invalid progress JSON (expected {PROGRESS_FORMAT})')
            return

        target = (DECKS / 'progress.json').resolve()
        assert target.parent == DECKS.resolve()
        tmp = target.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
        tmp.replace(target)

        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(b'{"ok":true}\n')

    def _handle_put_book(self, book_id: str):
        data = self._read_json_body(25_000_000)
        if data is None:
            return
        if data.get('format') != BOOK_FORMAT or not isinstance(data.get('cards'), list):
            self.send_error(400, f'Invalid book deck JSON (expected {BOOK_FORMAT})')
            return

        target = (DECKS / f'{book_id}.json').resolve()
        assert target.parent == DECKS.resolve()
        tmp = target.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        tmp.replace(target)

        manifest_path = DECKS / 'manifest.json'
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            units = {u for c in data['cards'] for u in c.get('units', [])}
            for item in manifest.get('books', []):
                if item.get('id') == book_id:
                    item['cardCount'] = len(data['cards'])
                    item['unitCount'] = len(units)
                    break
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(b'{"ok":true}\n')


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8785
    server = ThreadingHTTPServer(('127.0.0.1', port), AnkiRequestHandler)
    print(f'Serving {SITE} at http://127.0.0.1:{port}/ (direct PUT to site/decks/*.json & progress.json enabled)')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
