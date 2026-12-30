/**
 * Layer 1 · 静态词书 JSON 读写存储（<book>.json）
 * - 本地文件句柄 / 本地开发服务 PUT：直接写回完整 <book>.json。
 * - 只读静态站点（localStorage）：对内置词书仅存轻量增量补丁（bug 标记与新增/修改词卡），
 *   避免将数 MB 的完整词书写入 5MB 配额的 localStorage 触发 QuotaExceededError。
 */
             
       
       
          
               
               
       
                            
                                                 

export const BOOK_FORMAT = 'yukar.anki.book.v3'         ;
export const BOOK_PATCH_FORMAT = 'yukar.anki.book.patch.v1'         ;
export const BOOK_STORAGE_PREFIX = 'yukar.anki.book.v3.';
export const BOOK_PATCH_PREFIX = 'yukar.anki.book.patch.v1.';
const LEGACY_BOOK_STORAGE_PREFIX = 'yukar.anki.book.v2.';
export const DEFAULT_UNIT = '未分单元';
export const MAX_CARDS_PER_BOOK = 50_000;

                                                                                         

                                        
                             
 

                                 
                                   
                             
                                 
                          
                 
 

                                  
             
                              
                 
 

                              
              
                              
                 
 

                                     
                                     
                         
 

                                       
               
                           
                                                
 

                                       
                                   
                       
                                                                              
                                        
 

                            
               
                      
 

const fileHandles = new Map                              ();
const writableHttpBooks = new Set        ();
const memoryBooks = new Map              ();
const baseBookSnapshots = new Map                                       ();

export function bookStorageKey(bookId        )         {
  return `${BOOK_STORAGE_PREFIX}${bookId}`;
}

export function bookPatchKey(bookId        )         {
  return `${BOOK_PATCH_PREFIX}${bookId}`;
}

export function normalizeUnitList(raw         )           {
  const list = Array.isArray(raw)
    ? raw
    : typeof raw === 'string'
      ? raw.split('|')
      : [];
  const cleaned           = [];
  for (const item of list) {
    if (typeof item !== 'string') continue;
    const trimmed = item.trim();
    if (trimmed && !cleaned.includes(trimmed)) {
      cleaned.push(trimmed);
    }
  }
  return cleaned.length > 0 ? cleaned : [DEFAULT_UNIT];
}

function wordKey(word        )         {
  return word.normalize('NFKC').trim().toLowerCase();
}

function cardContentSignature(card      )         {
  const { bug: _bug, ...content } = card;
  return JSON.stringify(content);
}

function snapshotBaseBook(book      )       {
  const map = new Map                          ();
  for (const card of book.cards) {
    map.set(wordKey(card.word), {
      bug: card.bug === true,
      contentHash: cardContentSignature(card)
    });
  }
  baseBookSnapshots.set(book.id, map);
}

function buildBookPatch(book      , baseMap                               )                        {
  const bugs                          = {};
  const changedCards         = [];

  for (const card of book.cards) {
    const key = wordKey(card.word);
    const base = baseMap.get(key);
    const isBug = card.bug === true;
    if (!base) {
      changedCards.push(card);
      continue;
    }
    if (cardContentSignature(card) !== base.contentHash) {
      changedCards.push(card);
      continue;
    }
    if (isBug !== base.bug) {
      bugs[key] = isBug;
    }
  }

  const hasBugs = Object.keys(bugs).length > 0;
  const hasCards = changedCards.length > 0;
  if (!hasBugs && !hasCards) return null;

  const patch                 = { format: BOOK_PATCH_FORMAT };
  if (hasBugs) patch.bugs = bugs;
  if (hasCards) patch.cards = changedCards;
  return patch;
}

function validatePhoneticRule(raw         )                           {
  if (raw === undefined || raw === null) return undefined;
  if (typeof raw !== 'object') {
    throw Error('language.phonetic 必须是对象。');
  }
  const obj = raw                           ;
  const rule               = {};
  if (obj.wrap !== undefined) {
    if (
      !Array.isArray(obj.wrap) ||
      obj.wrap.length !== 2 ||
      typeof obj.wrap[0] !== 'string' ||
      typeof obj.wrap[1] !== 'string'
    ) {
      throw Error('language.phonetic.wrap 必须是长度为 2 的字符串元组。');
    }
    rule.wrap = [obj.wrap[0], obj.wrap[1]];
  }
  if (obj.hideWhenSame !== undefined) {
    rule.hideWhenSame = Boolean(obj.hideWhenSame);
  }
  if (obj.speakSource !== undefined) {
    if (obj.speakSource !== 'word' && obj.speakSource !== 'phonetic') {
      throw Error('language.phonetic.speakSource 必须是 "word" 或 "phonetic"。');
    }
    rule.speakSource = obj.speakSource;
  }
  if (typeof obj.stripChars === 'string' && obj.stripChars) {
    rule.stripChars = obj.stripChars;
  }
  return Object.keys(rule).length > 0 ? rule : undefined;
}

export function validateLanguageSpec(raw         )               {
  if (!raw || typeof raw !== 'object') {
    throw Error('词书 JSON 缺少有效的 language 对象。');
  }
  const obj = raw                           ;
  const code = typeof obj.code === 'string' ? obj.code.trim() : '';
  const name = typeof obj.name === 'string' ? obj.name.trim() : '';
  if (!code || !name) {
    throw Error('词书 language.code 与 language.name 不能为空。');
  }
  const spec               = { code, name };
  if (typeof obj.locale === 'string' && obj.locale.trim()) {
    spec.locale = obj.locale.trim();
  }
  const phonetic = validatePhoneticRule(obj.phonetic);
  if (phonetic) spec.phonetic = phonetic;
  return spec;
}

function validateSense(raw         , word        )        {
  if (!raw || typeof raw !== 'object') {
    throw Error(`词条「${word}」包含无效的 sense 释义项。`);
  }
  const obj = raw                           ;
  const meaning = typeof obj.meaning === 'string' ? obj.meaning.trim() : '';
  if (!meaning || meaning.length > 8000) {
    throw Error(`词条「${word}」的释义 meaning 不能为空或过长。`);
  }
  const sense        = { meaning };
  if (typeof obj.pos === 'string' && obj.pos.trim()) {
    sense.pos = obj.pos.trim();
  }
  return sense;
}

function validateExample(raw         , word        )          {
  if (!raw || typeof raw !== 'object') {
    throw Error(`词条「${word}」包含无效例句。`);
  }
  const obj = raw                           ;
  const text = typeof obj.text === 'string' ? obj.text.trim() : '';
  if (!text || text.length > 8000) {
    throw Error(`词条「${word}」存在空的例句正文。`);
  }
  if (!Array.isArray(obj.highlights)) {
    throw Error(`词条「${word}」的例句缺少必选字段 highlights（字符串数组）。`);
  }
  const highlights = obj.highlights
    .filter((item)                 => typeof item === 'string')
    .map(item => item.trim())
    .filter(Boolean);
  if (highlights.length === 0) {
    throw Error(`词条「${word}」的例句 highlights 至少需要包含一项加粗词/词组。`);
  }
  const example          = { text, highlights };
  if (typeof obj.translation === 'string' && obj.translation.trim()) {
    example.translation = obj.translation.trim();
  }
  if (typeof obj.source === 'string' && obj.source.trim()) {
    example.source = obj.source.trim();
  }
  return example;
}

export function validateCard(raw         )       {
  if (!raw || typeof raw !== 'object') {
    throw Error('词书 JSON 中存在无效卡片记录。');
  }
  const row = raw                           ;
  const word = typeof row.word === 'string' ? row.word.trim() : '';
  if (!word || word.length > 8000) {
    throw Error('卡片 word 无效或过长。');
  }
  if (!Array.isArray(row.senses) || row.senses.length === 0) {
    throw Error(`词条「${word}」缺少有效的 senses 释义列表。`);
  }
  const senses = row.senses.map(item => validateSense(item, word));
  const units = normalizeUnitList(row.units);

  const card       = { word, senses, units };
  if (typeof row.phonetic === 'string' && row.phonetic.trim()) {
    card.phonetic = row.phonetic.trim();
  }
  if (typeof row.memory === 'string' && row.memory.trim()) {
    card.memory = row.memory.trim();
  }
  if (Array.isArray(row.examples) && row.examples.length > 0) {
    card.examples = row.examples.map(item => validateExample(item, word));
  }
  if (row.bug === true) {
    card.bug = true;
  }
  return card;
}

export function validateBook(raw         , fallbackId         )       {
  if (!raw || typeof raw !== 'object') {
    throw Error('不是有效的词书 JSON 文件。');
  }
  const obj = raw                           ;
  if (obj.format !== BOOK_FORMAT || !Array.isArray(obj.cards) || obj.cards.length > MAX_CARDS_PER_BOOK) {
    throw Error(`词书 JSON 格式不匹配（需要 ${BOOK_FORMAT}）或卡片数超限。`);
  }
  const id = typeof obj.id === 'string' && obj.id.trim() ? obj.id.trim() : fallbackId ?? '';
  const name = typeof obj.name === 'string' && obj.name.trim() ? obj.name.trim() : id;
  if (!id) {
    throw Error('词书 JSON 缺少 id 字段。');
  }
  const language = validateLanguageSpec(obj.language);
  const cards = obj.cards.map(validateCard);
  const seen = new Set        ();
  for (const card of cards) {
    const k = wordKey(card.word);
    if (seen.has(k)) {
      throw Error(`词书 JSON 中存在重复词条：${card.word}`);
    }
    seen.add(k);
  }
  const book       = { id, name, language, cards };
  if (typeof obj.license === 'string' && obj.license.trim()) {
    book.license = obj.license.trim();
  }
  return book;
}

export function serializeBook(book      , pretty = true)         {
  const payload           = {
    format: BOOK_FORMAT,
    id: book.id,
    name: book.name,
    language: book.language,
    ...(book.license ? { license: book.license } : {}),
    cards: book.cards
  };
  return (pretty ? JSON.stringify(payload, null, 2) : JSON.stringify(payload)) + '\n';
}

function purgeLegacyLocalBooks()       {
  try {
    const toRemove           = [];
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.startsWith(LEGACY_BOOK_STORAGE_PREFIX)) {
        toRemove.push(key);
      }
    }
    for (const key of toRemove) {
      localStorage.removeItem(key);
    }
  } catch {
    /* storage disabled */
  }
}

function writeStorageItem(key        , value        )          {
  try {
    localStorage.setItem(key, value);
    return true;
  } catch {
    // 清理旧版 v2 整书残留缓存后重试一次
    purgeLegacyLocalBooks();
    try {
      localStorage.setItem(key, value);
      return true;
    } catch {
      return false;
    }
  }
}

function readBookPatch(bookId        )                        {
  try {
    const raw = localStorage.getItem(bookPatchKey(bookId));
    if (!raw) return null;
    const obj = JSON.parse(raw)                           ;
    if (obj.format !== BOOK_PATCH_FORMAT) return null;
    const patch                 = { format: BOOK_PATCH_FORMAT };
    if (obj.bugs && typeof obj.bugs === 'object' && !Array.isArray(obj.bugs)) {
      const bugs                          = {};
      for (const [k, v] of Object.entries(obj.bugs                           )) {
        if (typeof v === 'boolean') bugs[k] = v;
      }
      if (Object.keys(bugs).length > 0) patch.bugs = bugs;
    }
    if (Array.isArray(obj.cards) && obj.cards.length > 0) {
      patch.cards = obj.cards.map(validateCard);
    }
    return patch.bugs || patch.cards ? patch : null;
  } catch {
    return null;
  }
}

function applyBookPatch(baseBook      , patch                )       {
  const merged = new Map              (
    baseBook.cards.map(card => [wordKey(card.word), { ...card, units: [...card.units] }])
  );
  if (patch.cards) {
    for (const saved of patch.cards) {
      const k = wordKey(saved.word);
      const existing = merged.get(k);
      if (!existing) {
        merged.set(k, saved);
        continue;
      }
      const units = [...existing.units];
      for (const u of saved.units) {
        if (!units.includes(u)) units.push(u);
      }
      const next       = {
        ...existing,
        ...saved,
        units
      };
      if (saved.bug) next.bug = true;
      else delete next.bug;
      merged.set(k, next);
    }
  }
  if (patch.bugs) {
    for (const [k, isBug] of Object.entries(patch.bugs)) {
      const existing = merged.get(k);
      if (!existing) continue;
      if (isBug) existing.bug = true;
      else delete existing.bug;
    }
  }
  return {
    ...baseBook,
    cards: [...merged.values()]
  };
}

function mergeWithCachedBook(baseBook      , cachedBook      )       {
  const merged = new Map              (
    baseBook.cards.map(card => [wordKey(card.word), { ...card, units: [...card.units] }])
  );
  for (const saved of cachedBook.cards) {
    const k = wordKey(saved.word);
    const existing = merged.get(k);
    if (!existing) {
      merged.set(k, saved);
      continue;
    }
    const units = [...existing.units];
    for (const u of saved.units) {
      if (!units.includes(u)) units.push(u);
    }
    const next       = {
      ...existing,
      units,
      senses: saved.senses.length > 0 ? saved.senses : existing.senses
    };
    if (saved.examples && saved.examples.length > 0) {
      const examples            = [...(existing.examples ?? [])];
      for (const ex of saved.examples) {
        if (!examples.some(item => item.text === ex.text)) examples.push(ex);
      }
      next.examples = examples;
    }
    if (saved.bug) next.bug = true;
    else delete next.bug;
    merged.set(k, next);
  }
  return {
    ...baseBook,
    cards: [...merged.values()]
  };
}

function readLocalBook(bookId        )              {
  try {
    const raw = localStorage.getItem(bookStorageKey(bookId));
    if (!raw) return null;
    return validateBook(JSON.parse(raw), bookId);
  } catch {
    return null;
  }
}

export async function openBook(meta              , decksBaseUrl = './decks')                           {
  const mem = memoryBooks.get(meta.id);
  if (mem) {
    return { book: mem, channel: 'memory', notice: '当前词书暂存在内存中，关闭页面前请导出 JSON。' };
  }

  const handle = fileHandles.get(meta.id);
  if (handle) {
    const file = await handle.getFile();
    const book = validateBook(JSON.parse(await file.text()), meta.id);
    return { book, channel: 'file-handle', notice: '' };
  }

  const url = `${decksBaseUrl}/${meta.file}`;
  const response = await fetch(url, { cache: 'no-store' });
  if (!response.ok) {
    throw Error(`无法读取词书文件 ${meta.file}（HTTP ${response.status}）。`);
  }
  const serverWritable = response.headers.get('X-Anki-Writable') === '1';
  if (serverWritable) {
    writableHttpBooks.add(meta.id);
  }
  const baseBook = validateBook(await response.json(), meta.id);
  snapshotBaseBook(baseBook);

  if (serverWritable) {
    return { book: baseBook, channel: 'http-put', notice: '' };
  }

  const patch = readBookPatch(meta.id);
  if (patch) {
    return { book: applyBookPatch(baseBook, patch), channel: 'local-storage', notice: '' };
  }

  const cached = readLocalBook(meta.id);
  if (cached) {
    return { book: mergeWithCachedBook(baseBook, cached), channel: 'local-storage', notice: '' };
  }
  return { book: baseBook, channel: 'local-storage', notice: '' };
}

export async function saveBook(
  book      ,
  meta              ,
  decksBaseUrl = './decks'
)                       {
  const handle = fileHandles.get(book.id);
  if (handle) {
    try {
      const writable = await handle.createWritable();
      await writable.write(serializeBook(book, true));
      await writable.close();
      memoryBooks.delete(book.id);
      return { ok: true, channel: 'file-handle', notice: '' };
    } catch {
      // 写回失败降级
    }
  }

  if (writableHttpBooks.has(book.id) && !meta.local) {
    try {
      const res = await fetch(`${decksBaseUrl}/${meta.file}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: serializeBook(book, true)
      });
      if (res.ok) {
        snapshotBaseBook(book);
        memoryBooks.delete(book.id);
        return { ok: true, channel: 'http-put', notice: '' };
      }
    } catch {
      // 写回失败降级
    }
  }

  // 只读静态站：对服务器托管的内置词书仅存轻量增量补丁（bug / 新增词条），彻底避开 localStorage 5MB 上限
  const baseMap = !meta.local ? baseBookSnapshots.get(book.id) : undefined;
  if (baseMap) {
    const patch = buildBookPatch(book, baseMap);
    try {
      localStorage.removeItem(bookStorageKey(book.id));
    } catch {
      /* ignore */
    }
    if (!patch) {
      try {
        localStorage.removeItem(bookPatchKey(book.id));
      } catch {
        /* ignore */
      }
      memoryBooks.delete(book.id);
      return { ok: true, channel: 'local-storage', notice: '' };
    }
    if (writeStorageItem(bookPatchKey(book.id), JSON.stringify(patch))) {
      memoryBooks.delete(book.id);
      return { ok: true, channel: 'local-storage', notice: '' };
    }
  }

  // 完全本地导入且无文件句柄的词书：使用紧凑 JSON 写入 localStorage
  if (writeStorageItem(bookStorageKey(book.id), serializeBook(book, false))) {
    memoryBooks.delete(book.id);
    return { ok: true, channel: 'local-storage', notice: '' };
  }

  memoryBooks.set(book.id, book);
  return {
    ok: false,
    channel: 'memory',
    notice: `无法将词书「${book.name}」保存到浏览器，请在关闭页面前导出 ${book.id}.json。`
  };
}

export function supportsFileSystemAccess()          {
  return typeof window !== 'undefined' && typeof (window                ).showOpenFilePicker === 'function';
}

export async function openLocalBookWithPicker()                                                   {
  const picker = (window                ).showOpenFilePicker;
  if (!picker) return null;
  const handles = await picker({
    multiple: false,
    types: [{ description: '词书 JSON 文件', accept: { 'application/json': ['.json'] } }]
  });
  const handle = handles[0];
  if (!handle) return null;
  const file = await handle.getFile();
  const fallbackId = handle.name.replace(/\.json$/i, '') || 'custom';
  const book = validateBook(JSON.parse(await file.text()), fallbackId);
  fileHandles.set(book.id, handle);
  return { book, fileName: handle.name };
}

export function downloadBookJson(book      )       {
  const blob = new Blob([serializeBook(book, true)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${book.id}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/storage/bookStore.ts