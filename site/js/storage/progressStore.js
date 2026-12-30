/**
 * Layer 1 · 动态学习进度存储（progress.json）
 * 与静态词书 <book>.json 彻底分离；支持防抖批量写回、关闭页面刷盘与独立导入导出。
 */
                                                                                   
                                                                                            

export const PROGRESS_FORMAT = 'yukar.anki.progress.v1'         ;
export const PROGRESS_STORAGE_KEY = 'yukar.anki.progress.v1';

                                                     
                                 
 

                                      
                       
                              
                 
 

                                       
                                   
                       
                                                                              
                                        
 

let progressFileHandle                              = null;
let progressHttpWritable = false;
let progressUrlCache = './decks/progress.json';

function emptyProgressStore()                {
  return { books: {} };
}

function validateReviewState(raw         )                     {
  if (!raw || typeof raw !== 'object') return null;
  const obj = raw                           ;
  const due = obj.due;
  const interval = obj.interval;
  if (
    typeof due !== 'number' ||
    !Number.isSafeInteger(due) ||
    due < 0 ||
    due > 8.64e15 ||
    typeof interval !== 'number' ||
    !Number.isInteger(interval) ||
    interval < 0 ||
    interval > 36500
  ) {
    return null;
  }
  return { due, interval };
}

export function validateProgressStore(raw         )                {
  if (!raw || typeof raw !== 'object') {
    throw Error('不是有效的学习进度 JSON 文件。');
  }
  const obj = raw                           ;
  if (obj.format !== PROGRESS_FORMAT || !obj.books || typeof obj.books !== 'object' || Array.isArray(obj.books)) {
    throw Error(`学习进度格式不匹配，需要 ${PROGRESS_FORMAT}。`);
  }
  const books                               = {};
  for (const [bookId, rawBook] of Object.entries(obj.books                           )) {
    if (!bookId.trim() || !rawBook || typeof rawBook !== 'object' || Array.isArray(rawBook)) continue;
    const bookProgress               = {};
    for (const [wordKey, rawState] of Object.entries(rawBook                           )) {
      const state = validateReviewState(rawState);
      if (state && state.due > 0) {
        bookProgress[wordKey] = state;
      }
    }
    if (Object.keys(bookProgress).length > 0) {
      books[bookId] = bookProgress;
    }
  }
  return { books };
}

export function serializeProgressStore(store               )         {
  const payload               = {
    format: PROGRESS_FORMAT,
    books: store.books
  };
  return JSON.stringify(payload) + '\n';
}

function readLocalProgress()                       {
  try {
    const raw = localStorage.getItem(PROGRESS_STORAGE_KEY);
    if (!raw) return null;
    return validateProgressStore(JSON.parse(raw));
  } catch {
    return null;
  }
}

export function mergeProgressStores(base               , incoming               )                {
  const books                               = {};
  for (const [bookId, entries] of Object.entries(base.books)) {
    books[bookId] = { ...entries };
  }
  for (const [bookId, entries] of Object.entries(incoming.books)) {
    const target = books[bookId] ?? {};
    for (const [wordKey, state] of Object.entries(entries)) {
      target[wordKey] = state;
    }
    books[bookId] = target;
  }
  return { books };
}

export async function loadProgress(progressUrl = './decks/progress.json')                               {
  progressUrlCache = progressUrl;

  if (progressFileHandle) {
    const file = await progressFileHandle.getFile();
    const store = validateProgressStore(JSON.parse(await file.text()));
    return { store, channel: 'file-handle', notice: '' };
  }

  let remote                       = null;
  try {
    const response = await fetch(progressUrl, { cache: 'no-store' });
    progressHttpWritable = response.headers.get('X-Anki-Writable') === '1';
    if (response.ok) {
      remote = validateProgressStore(await response.json());
    }
  } catch {
    progressHttpWritable = false;
  }

  if (progressHttpWritable) {
    return {
      store: remote ?? emptyProgressStore(),
      channel: 'http-put',
      notice: ''
    };
  }

  const cached = readLocalProgress();
  if (remote && cached) {
    return {
      store: mergeProgressStores(remote, cached),
      channel: 'local-storage',
      notice: ''
    };
  }
  return {
    store: cached ?? remote ?? emptyProgressStore(),
    channel: 'local-storage',
    notice: ''
  };
}

export async function saveProgress(
  store               ,
  options                          = {}
)                       {
  const payload = serializeProgressStore(store);

  if (progressFileHandle) {
    try {
      const writable = await progressFileHandle.createWritable();
      await writable.write(payload);
      await writable.close();
      return { ok: true, channel: 'file-handle', notice: '' };
    } catch {
      // 写回失败降级
    }
  }

  if (progressHttpWritable) {
    try {
      const res = await fetch(progressUrlCache, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: payload,
        keepalive: Boolean(options.keepalive)
      });
      if (res.ok) {
        return { ok: true, channel: 'http-put', notice: '' };
      }
    } catch {
      // 写回失败降级
    }
  }

  try {
    localStorage.setItem(PROGRESS_STORAGE_KEY, payload);
    return { ok: true, channel: 'local-storage', notice: '' };
  } catch {
    return {
      ok: false,
      channel: 'memory',
      notice: '无法将学习进度保存到浏览器，请在关闭页面前导出 progress.json。'
    };
  }
}

                                         
                   
                                                          
 

/**
 * 防抖批量刷盘控制器：高频评分合并写入 progress.json，页面切后台/卸载时立即刷盘。
 */
export function createProgressSync(
  getStore                     ,
  onOutcome                                ,
  debounceMs = 2000
)                         {
  let dirty = false;
  let timer                                       = null;

  async function flush(keepalive = false)                              {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
    if (!dirty) return null;
    dirty = false;
    const outcome = await saveProgress(getStore(), { keepalive });
    onOutcome(outcome);
    return outcome;
  }

  function schedule()       {
    dirty = true;
    if (timer !== null) clearTimeout(timer);
    timer = setTimeout(() => {
      void flush(false);
    }, debounceMs);
  }

  return { schedule, flush };
}

export function getBookProgressMap(store               , bookId        )               {
  let map = store.books[bookId];
  if (!map) {
    map = {};
    store.books[bookId] = map;
  }
  return map;
}

export async function openLocalProgressWithPicker()                                                             {
  const picker = (window                ).showOpenFilePicker;
  if (!picker) return null;
  const handles = await picker({
    multiple: false,
    types: [{ description: '学习进度 JSON 文件', accept: { 'application/json': ['.json'] } }]
  });
  const handle = handles[0];
  if (!handle) return null;
  const file = await handle.getFile();
  const store = validateProgressStore(JSON.parse(await file.text()));
  progressFileHandle = handle;
  return { store, fileName: handle.name };
}

export function downloadProgressJson(store               )       {
  const blob = new Blob([serializeProgressStore(store)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'progress.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/storage/progressStore.ts