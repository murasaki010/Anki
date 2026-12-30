/**
 * 插件 · 词书与进度管理（JSON / CSV）
 * 设置面板动作区挂载简洁的「管理词书」按钮，点击打开纯按钮子弹窗管理静态词书与动态 progress.json。
 */
                                                                     
                                                          
import {
  MAX_CARDS_PER_BOOK,
  downloadBookJson,
  openLocalBookWithPicker,
  supportsFileSystemAccess,
  validateBook
} from '../storage/bookStore.js';
                                                                  
import {
  downloadProgressJson,
  openLocalProgressWithPicker,
  validateProgressStore
} from '../storage/progressStore.js';
import { cardKey, listUnits, mergeUnits, normalizeUnits } from '../modules/deck.js';
                                                               

                              
                
                     
                       
                       
 

function parseSensesFromText(raw        )          {
  const text = raw.trim();
  const match = text.match(/^([a-zA-Z]{1,6}\.)\s+(.+)$/);
  if (match) {
    return [{ pos: match[1], meaning: match[2].trim() }];
  }
  return [{ meaning: text }];
}

export function makeImportedCard(
  word        ,
  meaning        ,
  unit                             = '',
  example = ''
)       {
  const unitValues = Array.isArray(unit) ? unit : [unit];
  if ([word, meaning, example, ...unitValues].some(v => typeof v !== 'string' || v.length > 8000)) {
    throw Error('字段无效或过长。');
  }
  const cleanWord = word.trim();
  const cleanMeaning = meaning.trim();
  if (!cleanWord || !cleanMeaning) {
    throw Error('单词和释义不能为空。');
  }
  const card       = {
    word: cleanWord,
    senses: parseSensesFromText(cleanMeaning),
    units: normalizeUnits(unit)
  };
  const cleanExample = example.trim();
  if (cleanExample) {
    card.examples = [{ text: cleanExample, highlights: [cleanWord] }];
  }
  return card;
}

export function parseTable(text        )         {
  const rows             = [];
  const first = text.split('\n').find(line => line.trim()) || '';
  const separator = first.replace(/"(?:[^"]|"")*"/g, '').includes('\t') ? '\t' : ',';
  let row           = [];
  let field = '';
  let quoted = false;
  let closed = false;

  const endField = () => {
    row.push(field);
    field = '';
    closed = false;
  };
  const endRow = () => {
    endField();
    if (row.some(c => c.trim())) rows.push(row);
    row = [];
  };

  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c !== '"') field += c;
      else if (text[i + 1] === '"') {
        field += '"';
        i++;
      } else {
        quoted = false;
        closed = true;
      }
    } else if (c === separator) {
      endField();
    } else if (c === '\n') {
      endRow();
    } else if (c === '"' && !field && !closed) {
      quoted = true;
    } else if (closed || c === '"') {
      throw Error(`第 ${rows.length + 1} 条记录的引号格式不正确。`);
    } else {
      field += c;
    }
  }
  if (quoted) throw Error('存在未闭合的引号。');
  endRow();

  if (
    ['word', '单词'].includes(rows[0]?.[0]?.trim().toLowerCase() ?? '') &&
    ['meaning', '释义', '中文释义'].includes(rows[0]?.[1]?.trim().toLowerCase() ?? '')
  ) {
    rows.shift();
  }
  if (!rows.length) throw Error('没有找到卡片。');

  return rows.map((fields, i) => {
    if (fields.length < 2 || fields.length > 4) {
      throw Error(`第 ${i + 1} 张卡应有 2–4 列；包含逗号的字段请用双引号。`);
    }
    try {
      return makeImportedCard(fields[0], fields[1], fields[2] ?? '', fields[3] ?? '');
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      throw Error(`第 ${i + 1} 张卡：${msg}`);
    }
  });
}

export function mergeImportedCards(existingCards                 , incoming                 )              {
  const merged = new Map              (existingCards.map(c => [cardKey(c.word), c]));
  const added = new Set        ();
  const updated = new Set        ();

  for (const card of incoming) {
    const id = cardKey(card.word);
    const old = merged.get(id);
    if (old) {
      const examples            = [...(old.examples ?? [])];
      for (const ex of card.examples ?? []) {
        if (!examples.some(item => item.text === ex.text)) examples.push(ex);
      }
      const next       = {
        ...old,
        word: card.word,
        senses: card.senses,
        units: mergeUnits(old.units, card.units)
      };
      if (examples.length > 0) next.examples = examples;
      merged.set(id, next);
      if (!added.has(id)) updated.add(id);
    } else {
      added.add(id);
      merged.set(id, card);
    }
  }

  if (merged.size > MAX_CARDS_PER_BOOK) {
    throw Error(`单本词书最多支持 ${MAX_CARDS_PER_BOOK} 张卡。`);
  }

  const allIncomingUnits = new Set(incoming.flatMap(c => c.units));
  const selectedUnit = allIncomingUnits.size === 1 ? [...allIncomingUnits][0] : '';

  return {
    cards: [...merged.values()],
    addedCount: added.size,
    updatedCount: updated.size,
    selectedUnit
  };
}

export function createBookManagerPlugin()             {
  let ctx                       = null;
  let dialogEl                           = null;
  let statusEl                              = null;

  function setStatus(message        )       {
    if (!statusEl) return;
    statusEl.textContent = message;
    statusEl.hidden = !message;
  }

  async function handleImport(text        )                {
    if (!ctx) return;
    if (text.length > 10_000_000) throw Error('文件过大，请分批导入。');
    const clean = text.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n');

    if (clean.trimStart().startsWith('{')) {
      const parsed = JSON.parse(clean)                       ;
      if (parsed.format === 'yukar.anki.progress.v1') {
        const progress = validateProgressStore(parsed);
        if (!confirm('将覆盖当前学习进度（progress.json），继续吗？')) return;
        await ctx.replaceProgress(progress);
        setStatus('已导入 progress.json。');
        return;
      }
      const imported = validateBook(parsed, ctx.getBook()?.id);
      if (!confirm(`将打开/替换词书「${imported.name}」（${imported.cards.length} 张卡），继续吗？`)) {
        return;
      }
      await ctx.loadExternalBook(imported, `${imported.id}.json`, 'local-storage');
      setStatus(`已加载「${imported.name}」（${imported.cards.length} 张）。`);
      return;
    }

    const book = ctx.getBook();
    const meta = ctx.getBookMeta();
    if (!book || !meta) throw Error('请先选择一本词书。');
    const incoming = parseTable(clean);
    const merged = mergeImportedCards(book.cards, incoming);
    book.cards = merged.cards;
    meta.cardCount = merged.cards.length;
    meta.unitCount = listUnits(merged.cards).length;
    await ctx.persistCurrentBook();
    ctx.refreshView(merged.selectedUnit);
    setStatus(`新增 ${merged.addedCount} 张、更新 ${merged.updatedCount} 张。`);
  }

  function ensureDialog()                    {
    if (dialogEl) return dialogEl;
    dialogEl = document.createElement('dialog');
    dialogEl.className = 'subdialog';
    dialogEl.setAttribute('aria-label', '管理词书');

    const panel = document.createElement('div');
    panel.className = 'panel';

    const header = document.createElement('div');
    header.className = 'panel-title';
    const title = document.createElement('strong');
    title.textContent = '管理词书';
    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'icon-close';
    closeBtn.setAttribute('aria-label', '关闭管理词书');
    closeBtn.textContent = '×';
    closeBtn.onclick = () => dialogEl?.close();
    header.append(title, closeBtn);

    const fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.accept = '.csv,.tsv,.txt,.json';
    fileInput.hidden = true;
    fileInput.onchange = async () => {
      const file = fileInput.files?.[0];
      if (!file) return;
      try {
        if (file.size > 20_000_000) throw Error('文件过大，请分批导入。');
        await handleImport(await file.text());
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        setStatus(`导入失败：${msg}`);
      } finally {
        fileInput.value = '';
      }
    };

    const localBookInput = document.createElement('input');
    localBookInput.type = 'file';
    localBookInput.accept = '.json';
    localBookInput.hidden = true;
    localBookInput.onchange = async () => {
      const file = localBookInput.files?.[0];
      if (!file || !ctx) return;
      try {
        const fallbackId = file.name.replace(/\.json$/i, '') || 'custom';
        const loaded = validateBook(JSON.parse(await file.text()), fallbackId);
        await ctx.loadExternalBook(loaded, file.name, 'local-storage');
        setStatus(`已打开 ${file.name}。`);
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        setStatus(`打开失败：${msg}`);
      } finally {
        localBookInput.value = '';
      }
    };

    const progressInput = document.createElement('input');
    progressInput.type = 'file';
    progressInput.accept = '.json';
    progressInput.hidden = true;
    progressInput.onchange = async () => {
      const file = progressInput.files?.[0];
      if (!file || !ctx) return;
      try {
        const store = validateProgressStore(JSON.parse(await file.text()));
        await ctx.replaceProgress(store);
        setStatus(`已导入 ${file.name}。`);
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        setStatus(`导入失败：${msg}`);
      } finally {
        progressInput.value = '';
      }
    };

    const makeBtn = (label        , onClick            )                    => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = label;
      btn.onclick = onClick;
      return btn;
    };

    const bookRow = document.createElement('div');
    bookRow.className = 'import-row';
    bookRow.append(
      makeBtn('导入词表…', () => fileInput.click()),
      makeBtn('打开本地词书…', async () => {
        if (!ctx) return;
        if (supportsFileSystemAccess()) {
          try {
            const picked = await openLocalBookWithPicker();
            if (!picked) return;
            await ctx.loadExternalBook(picked.book, picked.fileName, 'file-handle');
            setStatus(`已打开 ${picked.fileName}。`);
          } catch (err) {
            if (err instanceof DOMException && err.name === 'AbortError') return;
            const msg = err instanceof Error ? err.message : String(err);
            setStatus(`打开失败：${msg}`);
          }
          return;
        }
        localBookInput.click();
      }),
      makeBtn('导出词书 JSON', () => {
        const book = ctx?.getBook();
        if (book) downloadBookJson(book);
      })
    );

    const divider = document.createElement('hr');
    divider.className = 'panel-divider';

    const progressRow = document.createElement('div');
    progressRow.className = 'import-row';
    progressRow.append(
      makeBtn('打开进度 JSON…', async () => {
        if (!ctx) return;
        if (supportsFileSystemAccess()) {
          try {
            const picked = await openLocalProgressWithPicker();
            if (!picked) return;
            await ctx.replaceProgress(picked.store, 'file-handle');
            setStatus(`已打开 ${picked.fileName}。`);
          } catch (err) {
            if (err instanceof DOMException && err.name === 'AbortError') return;
            const msg = err instanceof Error ? err.message : String(err);
            setStatus(`打开失败：${msg}`);
          }
          return;
        }
        progressInput.click();
      }),
      makeBtn('导出 progress.json', () => {
        if (ctx) downloadProgressJson(ctx.getProgress());
      })
    );

    statusEl = document.createElement('p');
    statusEl.setAttribute('role', 'status');
    statusEl.hidden = true;

    panel.append(header, bookRow, divider, progressRow, fileInput, localBookInput, progressInput, statusEl);
    dialogEl.append(panel);
    dialogEl.onclick = event => {
      if (event.target === dialogEl) dialogEl?.close();
    };
    document.body.append(dialogEl);
    return dialogEl;
  }

  return {
    id: 'book-manager',
    name: '词书与进度管理',

    setup(context               )       {
      ctx = context;

      const actionBtn = document.createElement('button');
      actionBtn.type = 'button';
      actionBtn.className = 'settings-action-btn';

      const label = document.createElement('span');
      label.textContent = '管理词书';

      const chevron = document.createElement('span');
      chevron.className = 'action-chevron';
      chevron.setAttribute('aria-hidden', 'true');
      chevron.textContent = '›';

      actionBtn.append(label, chevron);
      actionBtn.onclick = () => {
        const dlg = ensureDialog();
        setStatus('');
        dlg.showModal();
      };
      ctx.actionSlot.append(actionBtn);
    },

    onBookLoad(_book             , _meta                     , _channel                    )       {
      setStatus('');
    }
  };
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/plugins/bookManager.ts