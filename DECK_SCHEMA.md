# 词书与学习进度 JSON 使用文档（v3 Schema）

本文档定义 `site/decks/` 目录下全部 JSON 文件的格式规范与校验规则，可直接作为词书数据转换或新词书生成的契约说明。

核心原则：
- **动静分离**：静态词书 `<book>.json` 不存任何复习时间（`due` / `interval`）；所有学习进度独立存放在 `progress.json`。
- **语言自描述**：前端不硬编码任何语种，所有语言名称、TTS 区域码与注音规则均由词书 JSON 声明。
- **词性释义同行**：取消顶层 `pos` 字段，每张卡片使用 `senses: Sense[]`，词性与释义成对出现，避免重复渲染词性。
- **搭配融入例句**：取消独立的 `patterns` 字段，每条例句必须提供 `highlights: string[]` 标识需加粗的单词或词组。
- **仅保留勘误标记**：删除 `flag`，仅保留可选字段 `bug?: boolean`（正常词条省略该字段，仅当标记有误时设为 `true`）。

---

## 1. 词书目录：`site/decks/manifest.json`

### 字段说明

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `format` | `"yukar.anki.manifest.v3"` | 是 | 固定格式版本号 |
| `books` | `CatalogEntry[]` | 是 | 词书索引列表（语言下拉框由此动态聚合去重） |

`CatalogEntry` 结构：

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `id` | `string` | 是 | 词书唯一 ID，仅含小写字母/数字/连字符（如 `"cambridge"`、`"gre-reverse"`） |
| `name` | `string` | 是 | 词书显示名称 |
| `language` | `{ code: string, name: string }` | 是 | 语言主键（BCP-47 主标签，如 `"en"`、`"ja"`、`"fr"`）与界面显示名（如 `"英语"`、`"日语"`） |
| `file` | `string` | 是 | 同目录下的词书文件名（通常为 `"<id>.json"`） |
| `aliases` | `string[]` | 否 | URL `?book=` 直达别名（如 `["gre"]`） |
| `cardCount` | `number` | 是 | 词条总数（非负整数） |
| `unitCount` | `number` | 是 | 去重后的单元总数（非负整数） |

### 示例

```json
{
  "format": "yukar.anki.manifest.v3",
  "books": [
    {
      "id": "cambridge",
      "name": "剑桥进阶",
      "language": { "code": "en", "name": "英语" },
      "file": "cambridge.json",
      "cardCount": 547,
      "unitCount": 20
    },
    {
      "id": "gre-reverse",
      "name": "GRE逆序",
      "language": { "code": "en", "name": "英语" },
      "file": "gre-reverse.json",
      "aliases": ["gre"],
      "cardCount": 6483,
      "unitCount": 227
    },
    {
      "id": "n2",
      "name": "新完全マスター語彙 N2",
      "language": { "code": "ja", "name": "日语" },
      "file": "n2.json",
      "cardCount": 249,
      "unitCount": 6
    }
  ]
}
```

---

## 2. 单本词书：`site/decks/<id>.json`

### 顶层字段

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `format` | `"yukar.anki.book.v3"` | 是 | 固定格式版本号 |
| `id` | `string` | 是 | 与文件名 `<id>.json` 和 `manifest.json` 保持一致 |
| `name` | `string` | 是 | 词书名称 |
| `language` | `LanguageSpec` | 是 | 完整语言配置（见下表） |
| `license` | `string` | 否 | 版权或语料许可声明 |
| `cards` | `Card[]` | 是 | 词卡列表（上限 50,000 张；`word` 经 NFKC + trim + lowercase 归一化后不可重复） |

### `LanguageSpec` 与 `PhoneticRule`

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `code` | `string` | 是 | 语言主键（用于分类、URL `?lang=`、HTML `lang`） |
| `name` | `string` | 是 | 语言显示名（用于下拉框和语音错误提示） |
| `locale` | `string` | 否 | TTS 语音合成与音标 `lang` 区域码（如 `"en-GB"`、`"ja-JP"`、`"fr-FR"`），省略时回退 `code` |
| `phonetic.wrap` | `[string, string]` | 否 | 注音展示包裹符；英语设为 `["/", "/"]`，日语省略 |
| `phonetic.hideWhenSame` | `boolean` | 否 | 为 `true` 时，若 `card.phonetic === card.word` 则隐藏注音（如日语纯假名词） |
| `phonetic.speakSource` | `"word" \| "phonetic"` | 否 | TTS 朗读来源：默认 `"word"`；日语设为 `"phonetic"` 以优先读假名 |
| `phonetic.stripChars` | `string` | 否 | 朗读 `phonetic` 前剔除的占位字符（如日语 `"～"`） |

常用语言预设参考：
- **英语**：`{ "code": "en", "name": "英语", "locale": "en-GB", "phonetic": { "wrap": ["/", "/"] } }`
- **日语**：`{ "code": "ja", "name": "日语", "locale": "ja-JP", "phonetic": { "hideWhenSame": true, "speakSource": "phonetic", "stripChars": "～" } }`
- **法语**：`{ "code": "fr", "name": "法语", "locale": "fr-FR", "phonetic": { "wrap": ["/", "/"] } }`

### `Card` 结构

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `word` | `string` | 是 | 词条正面，非空且书内唯一（NFKC 小写归一化） |
| `senses` | `Sense[]` | 是 | 释义列表，至少 1 条；前端将每条的 `pos` 与 `meaning` 渲染在同一行 |
| `units` | `string[]` | 是 | 所属单元列表，至少 1 项（一词可跨多个单元） |
| `phonetic` | `string` | 否 | 音标 / 假名 / 拼音（不带外层 `/` 或 `[]`） |
| `memory` | `string` | 否 | 助记信息（词根拆解、词族对比、日语动词活用等） |
| `examples` | `Example[]` | 否 | 例句列表（若无例句直接省略该字段） |
| `bug` | `boolean` | 否 | 内容勘误标记；正常卡片省略，仅有误待修时设为 `true` |

#### `Sense` 结构

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `pos` | `string` | 否 | 词性（如 `"n."`、`"adj."`、`"vt."`、`"五段他动词"`）；无词性可省略 |
| `meaning` | `string` | 是 | **纯中文释义**，不要再重复包含音标 `[...]` 或词性前缀（如 `"n."`） |

#### `Example` 结构

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `text` | `string` | 是 | 例句正文 |
| `highlights` | `string[]` | **是** | **至少 1 项**；本句中需加粗的单词、连续词组或不连续搭配片段（必须与句中出现的词形一致，如 `["abandoned its plan"]` 或 `["たとえ", "ても"]`） |
| `translation` | `string` | 否 | 例句中文译文或搭配说明 |
| `source` | `string` | 否 | 出处标注（Tatoeba 例句格式为 `"<sentenceId>:<author>"`） |

### 转换旧词书 JSON 的关键规则

1. **升级头部**：`format` 改为 `"yukar.anki.book.v3"`，`language` 从字符串改为 `LanguageSpec` 对象。
2. **清理旧字段**：删除每张卡的 `due`、`interval`、`flag`、`pos`、`patterns`，将 `unit` 改名为 `units`，`ipa` 改名为 `phonetic`（空字符串直接省略）。
3. **拆分 `senses`**：
   - 去除原 `meaning` 开头残留的 `[音标]`；
   - 按多词性切分为多条 `{ pos, meaning }`（如 `"a. 抽象的；n. 摘要；vt. 提炼"` → 3 条 `Sense`），确保 `meaning` 内不再重复出现词性缩写；
   - 原 `meaning` 中未带词性但有独立 `pos` 的（如 `cambridge.json`、`n2.json`），直接组装为 `[{ "pos": 原pos, "meaning": 原meaning }]`。
4. **改写 `examples`（融合原 `patterns`）**：
   - 原 `[text, credit]` 元组转为 `{ text, highlights, ...(credit ? { source: credit } : {}) }`；
   - `highlights` 必填：优先加粗本句中的固定搭配/词组（如 `"peer pressure"`、`"account for"`、`"約束を守る"`），若为普通例句则填写本词在句中的实际屈折/变形形式（如词条 `abandon`，句中是 `abandoned`，则填 `["abandoned"]`）；
   - 原 `patterns` 中的高频搭配可直接转化为补充例句或并入现有例句的 `highlights` 中。

### 词书完整示例

**英语词书示例**：
```json
{
  "format": "yukar.anki.book.v3",
  "id": "hongbaoshu",
  "name": "红宝书",
  "language": {
    "code": "en",
    "name": "英语",
    "locale": "en-GB",
    "phonetic": {
      "wrap": ["/", "/"]
    }
  },
  "cards": [
    {
      "word": "abstract",
      "phonetic": "ˈæbstrækt",
      "units": ["Word List 01"],
      "senses": [
        { "pos": "adj.", "meaning": "抽象的；抽象派的" },
        { "pos": "n.", "meaning": "摘要，梗概；抽象" },
        { "pos": "vt.", "meaning": "摘要，提炼；抽象化" }
      ],
      "memory": "abs (离开) + tract (拉) → 离开拉 → 摘要",
      "examples": [
        {
          "text": "To him, hunger was an abstract concept; he always had enough to eat.",
          "highlights": ["abstract concept"],
          "source": "1933:Zifre"
        }
      ]
    }
  ]
}
```

**日语词书示例**：
```json
{
  "format": "yukar.anki.book.v3",
  "id": "n2",
  "name": "新完全マスター語彙 N2",
  "language": {
    "code": "ja",
    "name": "日语",
    "locale": "ja-JP",
    "phonetic": {
      "hideWhenSame": true,
      "speakSource": "phonetic",
      "stripChars": "～"
    }
  },
  "cards": [
    {
      "word": "たとえ",
      "phonetic": "たとえ",
      "units": ["第1部 第01章 人間 第01课 親類・友人・知人"],
      "senses": [
        { "pos": "副词", "meaning": "即使；哪怕（后接ても、でも）" }
      ],
      "examples": [
        {
          "text": "たとえ反対されても、自分の考えを伝えたい。",
          "highlights": ["たとえ", "ても"],
          "translation": "即使遭到反对，我也想表达自己的想法。"
        }
      ]
    }
  ]
}
```

---

## 3. 动态学习进度：`site/decks/progress.json`

该文件由前端自动读写，不需要手动创建（本地开发服务 `tools/serve.py` 在文件不存在时会自动返回空文档）。

### 结构说明

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `format` | `"yukar.anki.progress.v1"` | 是 | 固定格式版本号 |
| `books` | `Record<bookId, Record<wordKey, ReviewState>>` | 是 | 按词书 `id` 隔离的进度表；`wordKey` 为词条 `word` 经 `NFKC + trim + lowercase` 归一化后的字符串 |

`ReviewState` 结构：
- `due`: `number` — 下次复习的毫秒级 Unix 时间戳（未学过的词条不写入该文件）
- `interval`: `number` — 当前间隔天数（非负整数）

### 示例

```json
{
  "format": "yukar.anki.progress.v1",
  "books": {
    "hongbaoshu": {
      "abstract": { "due": 1767100800000, "interval": 4 }
    },
    "n2": {
      "たとえ": { "due": 1767014400000, "interval": 1 }
    }
  }
}
```
