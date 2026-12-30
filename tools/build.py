"""Compile src/*.ts -> site/js/*.js and package dist/ (index.html + decks/*.json).

Never copy private /decks/ or /work/ into dist/.
"""
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
SITE = ROOT / 'site'
SITE_JS = SITE / 'js'

IMPORT_RE = re.compile(
    r"^import\s*\{([^}]+)\}\s*from\s*['\"](\.[^'\"]+)['\"]\s*;?\s*$",
    re.M,
)
EXPORT_DECL_RE = re.compile(
    r"^export\s+(async\s+function|const|let|var|function|class)\s+([A-Za-z_$][\w$]*)",
    re.M,
)
EXPORT_LIST_RE = re.compile(r"^export\s*\{([^}]+)\}\s*;?\s*$", re.M)


def compile_typescript() -> list[Path]:
    """Compile src/**/*.ts into site/js/**/*.js using tsc or Node 24 built-in TS stripping."""
    if SITE_JS.exists():
        shutil.rmtree(SITE_JS)
    SITE_JS.mkdir(parents=True, exist_ok=True)

    local_tsc = ROOT / 'node_modules' / '.bin' / 'tsc'
    tsc = str(local_tsc) if local_tsc.exists() else shutil.which('tsc')
    if tsc:
        subprocess.run([tsc, '-p', str(ROOT / 'tsconfig.json')], check=True)
        return sorted(SITE_JS.rglob('*.js'))

    ts_files = sorted(SRC.rglob('*.ts'))
    if not ts_files:
        raise RuntimeError(f'No TypeScript files found under {SRC}')

    pairs = [
        [str(src_file), str(SITE_JS / src_file.relative_to(SRC).with_suffix('.js'))]
        for src_file in ts_files
    ]
    node_script = (
        "import fs from 'node:fs';"
        "import path from 'node:path';"
        "import { stripTypeScriptTypes } from 'node:module';"
        "const pairs = JSON.parse(process.argv[1]);"
        "for (const [src, dst] of pairs) {"
        "  const code = fs.readFileSync(src, 'utf8');"
        "  const stripped = stripTypeScriptTypes(code, { mode: 'strip', sourceUrl: src });"
        "  fs.mkdirSync(path.dirname(dst), { recursive: true });"
        "  fs.writeFileSync(dst, stripped, 'utf8');"
        "}"
    )
    subprocess.run(['node', '--input-type=module', '-e', node_script, json.dumps(pairs)], check=True)
    return [Path(dst) for _, dst in pairs]


def _format_binding(raw_spec: str) -> str:
    bindings = []
    for item in raw_spec.split(','):
        part = item.strip()
        if not part:
            continue
        if ' as ' in part:
            src, alias = (x.strip() for x in part.split(' as ', 1))
            bindings.append(f'{src}: {alias}')
        else:
            bindings.append(part)
    return ', '.join(bindings)


def bundle_modules(entry: Path) -> str:
    """Inline relative ES modules under site/js/ into a single module script."""
    entry = entry.resolve()
    js_root = entry.parent
    module_ids: dict[Path, str] = {}
    chunks: list[str] = []
    visiting: set[Path] = set()

    def visit(path: Path, is_entry: bool = False) -> str:
        path = path.resolve()
        if path in module_ids:
            return module_ids[path]
        if path in visiting:
            raise RuntimeError(f'Circular ES module import involving {path}')
        visiting.add(path)

        source = path.read_text(encoding='utf-8')
        dep_map: dict[str, str] = {}
        for match in IMPORT_RE.finditer(source):
            rel = match.group(2)
            target = (path.parent / rel).resolve()
            assert target.is_relative_to(js_root) and target.is_file(), f'Missing module: {rel}'
            dep_map[rel] = visit(target, is_entry=False)

        def replace_import(match: re.Match[str]) -> str:
            bindings = _format_binding(match.group(1))
            return f'const {{ {bindings} }} = {dep_map[match.group(2)]};'

        body = IMPORT_RE.sub(replace_import, source)
        visiting.remove(path)

        if is_entry:
            chunks.append(body)
            return '__entry__'

        exports: list[str] = []

        def replace_export_decl(match: re.Match[str]) -> str:
            exports.append(match.group(2))
            return f'{match.group(1)} {match.group(2)}'

        body = EXPORT_DECL_RE.sub(replace_export_decl, body)

        def replace_export_list(match: re.Match[str]) -> str:
            for item in match.group(1).split(','):
                part = item.strip()
                if not part:
                    continue
                if ' as ' in part:
                    src, alias = (x.strip() for x in part.split(' as ', 1))
                    exports.append(f'{alias}: {src}')
                else:
                    exports.append(part)
            return ''

        body = EXPORT_LIST_RE.sub(replace_export_list, body)
        mod_id = f'__mod_{len(module_ids)}'
        module_ids[path] = mod_id
        rel_name = path.relative_to(js_root).as_posix()
        chunks.append(
            f'// --- {rel_name} ---\n'
            f'const {mod_id} = (() => {{\n'
            f'{body}\n'
            f'return {{ {", ".join(exports)} }};\n'
            f'}})();'
        )
        return mod_id

    visit(entry, is_entry=True)
    return '\n'.join(chunks)


def build(out_dir: Path | None = None) -> Path:
    compile_typescript()
    out = out_dir if out_dir is not None else ROOT / 'dist'
    out.mkdir(parents=True, exist_ok=True)

    html = (SITE / 'index.html').read_text(encoding='utf-8')
    for tag, content, start, end in [
        ('<link rel="stylesheet" href="style.css">', (SITE / 'style.css').read_text(encoding='utf-8'), '<style>', '</style>'),
        ('<script type="module" src="js/app.js"></script>', bundle_modules(SITE_JS / 'app.js'), '<script type="module">', '</script>'),
    ]:
        assert html.count(tag) == 1 and end not in content
        html = html.replace(tag, f'{start}\n{content}\n{end}')

    target = out / 'index.html'
    target.write_text('<!-- Generated by Project/Anki/tools/build.py. Edit src/ and site/ there. -->\n' + html, encoding='utf-8')

    # Copy static per-book JSON files + manifest.json alongside dist/index.html (skip personal progress.json)
    out_decks = out / 'decks'
    out_decks.mkdir(parents=True, exist_ok=True)
    for deck_file in sorted((SITE / 'decks').glob('*.json')):
        if deck_file.name == 'progress.json':
            continue
        shutil.copy2(deck_file, out_decks / deck_file.name)
    return target


if __name__ == '__main__':
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    build(out)
