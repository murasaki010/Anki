"""Compile the checked lesson rows into the web deck. No OCR tools needed."""
from collections import Counter

from . import DATA_DIR, ROOT, write_book_json
BOOK = '新世纪日本语教程'
LESSONS = ['発音（清音①）', '発音（清音②）', '発音（清音③・濁音・半濁音）', '発音（促音・撥音・長音・拗音）',
    'よろしくお願いします', '両親は名古屋にいます', '日本の四季', '東京', '大学生活', '友人との一日',
    '空港で待っています', '日本人の留学', 'インターネットと携帯電話', '一人っ子のしつけ', 'バレンタインデー',
    '日本生活のマナー', '男尊女卑の国？', '成人式', '言うは易く…', '日本語は難しい？', 'コンピューター社会',
    '日本旅行の思い出', 'コンビニ', '楊君の日記', '餃子作り', 'マイホーム', 'お金は万能か',
    '無事、日本に着きました', '失敗は成功の元', '旅に出よう']
POS = {'名':'名词', '形':'い形容词', '形動':'な形容词（形容动词）', '文形':'文语形容词', '副':'副词',
       '量':'量词', '数':'数词', '代':'代词', '連体':'连体词', '感':'感叹词', '助':'助词', '副助':'副助词',
       '終助':'终助词', '接':'接续词', '接头':'接头词', '接尾':'接尾词', '短语':'惯用表达', '地名':'名词（地名）'}
for kind, name in [('五','五段'), ('一','一段'), ('サ','サ变'), ('カ','カ变')]:
    for prefix, label in [('自','自动词'), ('他','他动词'), ('自他','自他动词')]:
        POS[prefix + kind] = name + label


def verb(word, kind):
    if kind == 'カ':
        return ['来ます（きます）', '来ない（こない）', '来て（きて）', '来た（きた）']
    if kind == 'サ':
        base = word.removesuffix('だ').removesuffix('する')
        return [base + end for end in ('します', 'しない', 'して', 'した')]
    base, last = word[:-1], word[-1]
    if kind == '一':
        assert last == 'る'
        return [base + end for end in ('ます','ない','て','た')]
    i = 'うくぐすつぬぶむる'.index(last)
    polite = 'いきぎしちにびみり'[i]
    if word in ('いらっしゃる', 'なさる', 'おっしゃる', 'くださる'):
        polite = 'い'
    te = ('って','いて','いで','して','って','んで','んで','んで','って')[i]
    if word == '行く':
        te = 'って'
    return [base + polite + 'ます', base + 'わかがさたなばまら'[i] + 'ない',
            base + te, base + te[:-1] + ('だ' if te.endswith('で') else 'た')]


def forms(word, parts):
    result = []
    if '形動' in parts:
        stem = word.removesuffix('だ')
        result.append('修饰名词：' + stem + ('＋名词' if stem == '同じ' else 'な＋名词') +
                      f'\n否定：{stem}ではない　过去：{stem}だった\n连接：{stem}で')
    if '形' in parts:
        stem = 'よ' if word in ('いい', '良い') else word[:-1]
        result.append(f'否定：{stem}くない　过去：{stem}かった\nて形：{stem}くて　副词形：{stem}く')
    if '文形' in parts:
        return '连用形：難く（かたく）　连体形：難き（かたき）'
    for part in parts:
        if part.startswith(('自','他')):
            forms = verb(word, part[-1])
            if part.endswith('サ') and not word.endswith('する'):
                result.append('辞书形：' + word.removesuffix('だ') + 'する')
            result.append('　'.join(k + '：' + v for k, v in zip(('ます形','ない形','て形','た形'), forms)))
    if word == '申し訳ない':
        result = ['礼貌形：申し訳ありません　过去：申し訳なかった', 'て形：申し訳なくて']
    return '\n'.join(result)   # 名词/副词等无活用的词留空，不写提示


def compile_deck():
    rows, count, seen = [], Counter(), set()
    for line in (DATA_DIR / 'japanese.tsv').read_text(encoding='utf-8').splitlines():
        index, word, reading, pos, meaning, text, credit = line.split('\t')
        n, j = map(int, index.split('.'))
        count[n] += 1
        assert count[n] == j and (n, word) not in seen and all(line.split('\t')), index
        seen.add((n, word))
        unit = f'{BOOK} · 第{n:02}课 {LESSONS[n-1]}'
        parts = pos.split('、')
        label = '／'.join(POS[p] for p in parts)
        rows.append([word, meaning, unit, label, forms(word, parts), [[text, '' if credit == '-' else credit]], reading])
    assert len(count) == len(LESSONS) and len(rows) == 1294
    write_book_json('xinshiji', BOOK, 'ja', rows)


if __name__ == '__main__':
    compile_deck()
