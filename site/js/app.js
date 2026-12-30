/**
 * Layer 3 · 极简核心 UI 协调与插件宿主
 * 核心仅保留：词书加载（静态）、学习进度同步（动态 progress.json）、单元筛选、
 * 基础闪卡复习（词性+释义同行、例句词组加粗）、语种无关 TTS 朗读、极简设置面板。
 */
                                                                                 
import {
  booksByLanguage,
  defaultBookId,
  findBookMeta,
  listLanguages,
  loadCatalog,
  resolveDirectBookId,
  upsertLocalBookMeta
} from './storage/catalog.js';
                                                         
import { openBook, saveBook } from './storage/bookStore.js';
                                                                 
import {
  createProgressSync,
  getBookProgressMap,
  loadProgress,
  saveProgress
} from './storage/progressStore.js';
import {
  buildCardView,
  filterByUnit,
  listUnits,
  pickNextCard
} from './modules/deck.js';
import {
  GRADES,
  computeBookProgress,
  loadBookSelection,
  loadLanguagePreference,
  recordGrade,
  saveBookSelection,
  saveLanguagePreference
} from './modules/progress.js';
import { renderProgressChart } from './modules/progressChart.js';
import { closeActiveDropdown, createDropdown, hasActiveDropdown } from './modules/dropdown.js';
import { speakCard, stopSpeech } from './modules/speech.js';
import {
  PluginHost,
  createBuiltinPlugins,
  readPluginPref,
  writePluginPref
} from './plugins/index.js';

function $                                     (id        )    {
  const el = document.getElementById(id);
  if (!el) throw Error(`Missing DOM element #${id}`);
  return el     ;
}

const languageSelect = createDropdown($('languageBox'), 'language');
const bookSelect = createDropdown($('bookBox'), 'book');
const unitSelect = createDropdown($('unitBox'), 'unit');
const settings = $                   ('settings');
const progressChartEl = $('progressChart');

const plugins = new PluginHost();

let catalog                 = [];
let activeMeta                      = null;
let activeBook              = null;
let activeBookChannel                     = 'local-storage';
let progressStore                = { books: {} };
let progressChannel                     = 'local-storage';
let current              = null;
let lastNotifiedCard              = null;
let timer                                       = null;
let loadToken = 0;

function showNotice(message        )       {
  const notice = $('notice');
  notice.textContent = message;
  notice.hidden = !message;
}

const progressSync = createProgressSync(
  () => progressStore,
  outcome => {
    progressChannel = outcome.channel;
    if (outcome.notice) showNotice(outcome.notice);
  },
  2000
);

function currentLanguageCode()         {
  return languageSelect.value;
}

function currentLanguageSpec()                      {
  if (activeBook) return activeBook.language;
  if (activeMeta) return { code: activeMeta.language.code, name: activeMeta.language.name };
  const lang = listLanguages(catalog).find(item => item.code === currentLanguageCode());
  return lang ? { code: lang.code, name: lang.name } : null;
}

function activeBookProgress() {
  return activeBook ? getBookProgressMap(progressStore, activeBook.id) : {};
}

function updateProgressChart()       {
  const cards = activeBook?.cards ?? [];
  const stats = computeBookProgress(cards, activeBookProgress());
  renderProgressChart(progressChartEl, stats, (container, s) =>
    plugins.renderProgressSummary(container, s)
  );
}

async function persistCurrentBook()                {
  if (!activeBook || !activeMeta) return;
  const result = await saveBook(activeBook, activeMeta);
  activeBookChannel = result.channel;
  showNotice(result.notice);
}

function populateLanguageSelect(preferredCode = '')         {
  const langs = listLanguages(catalog);
  const target = langs.some(item => item.code === preferredCode)
    ? preferredCode
    : langs[0]?.code ?? '';
  return languageSelect.setOptions(
    langs.map(item => ({ value: item.code, label: item.name })),
    target
  );
}

function populateBookSelect(langCode        , preferredBookId        )         {
  const list = booksByLanguage(catalog, langCode);
  const target = list.some(item => item.id === preferredBookId)
    ? preferredBookId
    : defaultBookId(catalog, langCode);
  return bookSelect.setOptions(
    list.map(item => ({ value: item.id, label: item.name })),
    target
  );
}

function populateUnitSelect(preferredUnit = '')       {
  const cards = activeBook?.cards ?? [];
  const units = listUnits(cards);
  unitSelect.setOptions(
    [{ value: '', label: '全部单元' }, ...units.map(unit => ({ value: unit, label: unit }))],
    units.includes(preferredUnit) ? preferredUnit : ''
  );
}

function speak()       {
  speakCard(current, currentLanguageSpec(), {
    onStatus: text => {
      $('audioStatus').textContent = text;
    },
    isCurrent: card => current === card
  });
}

function render()       {
  if (timer !== null) {
    clearTimeout(timer);
    timer = null;
  }
  const now = Date.now();
  const cards = activeBook?.cards ?? [];
  const group = filterByUnit(cards, unitSelect.value);
  const { current: picked, nextDue } = pickNextCard(group, activeBookProgress(), now);
  current = picked;

  $('answer').hidden = $('grades').hidden = true;
  $('reveal').hidden = $('forgot').hidden = false;
  $('next').hidden = true;
  $('tag').hidden = Boolean(current);
  $('audioStatus').textContent = '';
  $('actions').hidden = !current;

  const langSpec = currentLanguageSpec();
  const view = current && langSpec ? buildCardView(current, langSpec) : null;
  const langCode = langSpec?.code ?? 'zh-CN';
  $('ipa').lang = langSpec?.locale ?? langCode;
  $('ipa').hidden = !view || view.hidePhonetic;
  $('ipa').textContent = view ? view.phoneticText : '';
  $('word').lang = current ? langCode : 'zh-CN';
  $('examples').lang = langCode;

  plugins.emitCardRender(current);

  if (current !== lastNotifiedCard) {
    lastNotifiedCard = current;
    plugins.emitCardChange(current);
  }

  if (current) {
    $('tag').textContent = '';
    $('word').textContent = current.word;
    return;
  }

  $('word').textContent = group.length ? '暂时背完了' : '还没有卡片';
  $('tag').textContent = group.length
    ? `下次复习：${new Date(nextDue).toLocaleString('zh-CN')}`
    : '请切换词书或通过管理词书导入词表';
  if (Number.isFinite(nextDue)) {
    timer = setTimeout(render, Math.max(100, Math.min(nextDue - now, 2 ** 31 - 1)));
  }
}

function renderAnswer(card      )       {
  const langSpec = currentLanguageSpec();
  if (!langSpec) return;
  const view = buildCardView(card, langSpec);

  $('senses').replaceChildren(
    ...view.senses.map(sense => {
      const item = document.createElement('li');
      if (sense.pos) {
        const pos = document.createElement('span');
        pos.className = 'sense-pos';
        pos.textContent = sense.pos;
        item.append(pos);
      }
      const meaning = document.createElement('span');
      meaning.className = 'sense-meaning';
      meaning.textContent = sense.meaning;
      item.append(meaning);
      return item;
    })
  );

  $('memory').textContent = view.memory;
  $('memory').hidden = !view.memory;

  $('examples').hidden = !view.examples.length;
  $('examples').replaceChildren(
    ...view.examples.map(ex => {
      const item = document.createElement('li');
      for (const seg of ex.segments) {
        if (seg.bold) {
          const strong = document.createElement('strong');
          strong.textContent = seg.text;
          item.append(strong);
        } else {
          item.append(document.createTextNode(seg.text));
        }
      }
      if (ex.source) {
        const [id, author] = ex.source.split(':');
        if (id && author) {
          const source = document.createElement('a');
          source.href = `https://tatoeba.org/en/sentences/show/${id}`;
          source.textContent = `Tatoeba · ${author}`;
          source.target = '_blank';
          source.rel = 'noopener noreferrer';
          item.append(source);
        }
      }
      if (ex.translation) {
        const trans = document.createElement('p');
        trans.className = 'ex-trans';
        trans.textContent = ex.translation;
        item.append(trans);
      }
      return item;
    })
  );
}

function reveal(focus = false)       {
  if (!current || !$('answer').hidden) return;
  renderAnswer(current);
  $('reveal').hidden = $('forgot').hidden = true;
  $('answer').hidden = $('grades').hidden = false;
  $('grades').replaceChildren(
    ...GRADES.map(({ label }, grade) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      button.setAttribute('aria-keyshortcuts', String(grade + 1));
      button.onclick = () => rate(grade);
      return button;
    })
  );
  if (focus) $('word').focus({ preventScroll: true });
}

function advance()       {
  render();
  $('word').focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

function applyGrade(grade        )       {
  if (!current || !activeBook) return;
  recordGrade(getBookProgressMap(progressStore, activeBook.id), current.word, grade);
  progressSync.schedule();
  if (settings.open) updateProgressChart();
}

function rate(grade        )       {
  if (!current || $('grades').hidden) return;
  applyGrade(grade);
  advance();
}

function studyKey(forgot         )       {
  if (!current) return;
  if (!$('next').hidden) return advance();
  if (!$('answer').hidden) return forgot ? rate(0) : speak();
  reveal(true);
  if (forgot) {
    applyGrade(0);
    $('grades').hidden = true;
    $('next').hidden = false;
    $('tag').textContent = GRADES[0].label;
    $('tag').hidden = false;
  }
}

async function selectBook(bookId        , preferredUnit = '')                {
  const token = ++loadToken;
  stopSpeech();
  const meta = findBookMeta(catalog, bookId);
  if (!meta) {
    activeMeta = null;
    activeBook = null;
    lastNotifiedCard = null;
    populateUnitSelect('');
    updateProgressChart();
    plugins.emitBookLoad(null, null, activeBookChannel);
    render();
    return;
  }

  $('word').textContent = `正在读取 ${meta.name}…`;
  $('tag').textContent = meta.file;
  $('tag').hidden = false;
  $('actions').hidden = true;

  try {
    const loaded = await openBook(meta);
    if (token !== loadToken) return;
    activeMeta = meta;
    activeBook = loaded.book;
    activeBookChannel = loaded.channel;
    lastNotifiedCard = null;
    showNotice(loaded.notice);
    populateUnitSelect(preferredUnit);
    saveBookSelection(currentLanguageCode(), meta.id, unitSelect.value);
    updateProgressChart();
    plugins.emitBookLoad(activeBook, activeMeta, activeBookChannel);
    render();
  } catch (error) {
    if (token !== loadToken) return;
    const msg = error instanceof Error ? error.message : String(error);
    showNotice(`读取词书失败：${msg}`);
    activeMeta = null;
    activeBook = null;
    lastNotifiedCard = null;
    updateProgressChart();
    render();
  }
}

async function openLanguage(preferredBookId = '', preferredUnit = '')                {
  const langCode = currentLanguageCode();
  saveLanguagePreference(langCode);
  const saved = loadBookSelection(langCode);
  const chosenBookId = populateBookSelect(langCode, preferredBookId || saved.bookId);
  const chosenUnit = preferredBookId
    ? preferredUnit
    : chosenBookId === saved.bookId
      ? saved.unit
      : '';
  await selectBook(chosenBookId, chosenUnit);
}

async function loadExternalBook(
  book      ,
  fileName        ,
  channel                    
)                {
  const meta = upsertLocalBookMeta(catalog, book, fileName);
  populateLanguageSelect(book.language.code);
  saveLanguagePreference(book.language.code);
  populateBookSelect(book.language.code, meta.id);
  activeMeta = meta;
  activeBook = book;
  activeBookChannel = channel;
  lastNotifiedCard = null;
  populateUnitSelect('');
  saveBookSelection(book.language.code, meta.id, '');
  updateProgressChart();
  plugins.emitBookLoad(activeBook, activeMeta, activeBookChannel);
  render();
  await persistCurrentBook();
}

async function replaceProgress(
  store               ,
  channel                     
)                {
  progressStore = store;
  if (channel) progressChannel = channel;
  const outcome = await saveProgress(progressStore);
  progressChannel = outcome.channel;
  showNotice(outcome.notice);
  updateProgressChart();
  render();
}

// 绑定基础交互
$('reveal').onclick = () => studyKey(false);
$('forgot').onclick = () => studyKey(true);
$('next').onclick = advance;
$('speak').onclick = speak;
$('more').onclick = () => {
  updateProgressChart();
  plugins.emitSettingsOpen();
  settings.showModal();
};
$('closeSettings').onclick = () => settings.close();
settings.onclick = event => {
  if (event.target === settings) settings.close();
};
settings.addEventListener('cancel', event => {
  if (hasActiveDropdown()) {
    event.preventDefault();
    closeActiveDropdown(true);
  }
});
settings.onclose = () => {
  closeActiveDropdown(false);
  $('word').focus({ preventScroll: true });
};

unitSelect.onchange = () => {
  if (activeMeta) saveBookSelection(currentLanguageCode(), activeMeta.id, unitSelect.value);
  render();
};
bookSelect.onchange = () => {
  void selectBook(bookSelect.value, '');
};

document.addEventListener('visibilitychange', () => {
  if (document.hidden) {
    void progressSync.flush(true);
  } else if (!current && activeBook) {
    render();
  }
});
window.addEventListener('pagehide', () => {
  void progressSync.flush(true);
});

document.addEventListener('keydown', event => {
  if (
    !current ||
    settings.open ||
    Boolean(document.querySelector('dialog[open]')) ||
    event.defaultPrevented ||
    event.altKey ||
    event.ctrlKey ||
    event.metaKey ||
    event.shiftKey ||
    event.isComposing
  ) {
    return;
  }
  const target = event.target                      ;
  if (target?.closest('input, textarea, select, [contenteditable], a, summary, button:focus-visible')) return;
  if (event.key === ' ' || event.key === 'Enter') {
    event.preventDefault();
    if (!event.repeat) studyKey(event.key === 'Enter');
  } else if (/^[1-4]$/.test(event.key) && !$('grades').hidden && !event.repeat) {
    event.preventDefault();
    rate(Number(event.key) - 1);
  }
});

// 初始化插件系统
for (const plugin of createBuiltinPlugins()) {
  plugins.register(plugin);
}
plugins.setupAll({
  getLanguage: currentLanguageSpec,
  getBook: () => activeBook,
  getBookMeta: () => activeMeta,
  getBookChannel: () => activeBookChannel,
  getProgress: () => progressStore,
  getProgressChannel: () => progressChannel,
  getCurrentCard: () => current,
  speakCurrent: speak,
  persistCurrentBook,
  replaceProgress,
  loadExternalBook,
  refreshView: preferredUnit => {
    populateUnitSelect(preferredUnit ?? unitSelect.value);
    if (activeMeta) saveBookSelection(currentLanguageCode(), activeMeta.id, unitSelect.value);
    updateProgressChart();
    render();
  },
  focusWord: () => $('word').focus({ preventScroll: true }),
  showNotice,
  cardSlot: $('cardPluginSlot'),
  actionSlot: $('settingsActions'),
  pluginSlot: $('pluginSettings'),
  getPref: readPluginPref,
  setPref: writePluginPref
});

const url = new URL(location.href);
languageSelect.onchange = () => {
  if (url.searchParams.has('lang')) {
    url.searchParams.set('lang', currentLanguageCode());
    history.replaceState(null, '', url);
  }
  void openLanguage();
};

async function bootstrap()                {
  try {
    const [loadedCatalog, loadedProgress] = await Promise.all([
      loadCatalog(),
      loadProgress()
    ]);
    catalog = loadedCatalog;
    progressStore = loadedProgress.store;
    progressChannel = loadedProgress.channel;
    if (loadedProgress.notice) showNotice(loadedProgress.notice);
  } catch (error) {
    const msg = error instanceof Error ? error.message : String(error);
    showNotice(msg);
    render();
    return;
  }

  const availableCodes = listLanguages(catalog).map(item => item.code);
  const initialLang = loadLanguagePreference(url.searchParams.get('lang'), availableCodes);
  populateLanguageSelect(initialLang);

  const directId = resolveDirectBookId(catalog, currentLanguageCode(), url.searchParams.get('book'));
  if (directId) {
    const targetMeta = findBookMeta(catalog, directId);
    if (targetMeta && targetMeta.language.code !== currentLanguageCode()) {
      populateLanguageSelect(targetMeta.language.code);
    }
    url.searchParams.delete('book');
    history.replaceState(null, '', url);
  }
  await openLanguage(directId);
}

void bootstrap();


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/app.ts