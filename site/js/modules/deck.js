/**
 * Layer 2 · 词书处理核心模块（极简）
 * 负责词卡主键、单元筛选、SRS 队列调度、词组高亮切分与卡片视图组装。
 */
                                                                                  
import { DEFAULT_UNIT } from '../storage/bookStore.js';

                             
                       
              
                
                  
 

                              
               
                
 

                              
                          
                      
                 
 

                           
                       
                        
                  
                 
                          
                  
 

export function cardKey(word        )         {
  return word.normalize('NFKC').trim().toLowerCase();
}

export function normalizeUnits(unit                             = '')           {
  const items = Array.isArray(unit) ? unit : String(unit).split('|');
  const result           = [];
  for (const item of items) {
    const trimmed = item.trim();
    if (trimmed && !result.includes(trimmed)) result.push(trimmed);
  }
  return result.length > 0 ? result : [DEFAULT_UNIT];
}

export function mergeUnits(existing                   , incoming                   )           {
  const merged = [...existing];
  for (const u of incoming) {
    if (u && !merged.includes(u)) merged.push(u);
  }
  return merged.length > 0 ? merged : [DEFAULT_UNIT];
}

export function listUnits(cards                 )           {
  const unitSet = new Set        ();
  for (const card of cards) {
    for (const u of card.units) unitSet.add(u);
  }
  return [...unitSet].sort((a, b) => a.localeCompare(b, 'zh-CN', { numeric: true }));
}

export function filterByUnit(cards                 , selectedUnit        )         {
  if (!selectedUnit) return [...cards];
  return cards.filter(card => card.units.includes(selectedUnit));
}

export function getCardDue(card      , progress              )         {
  return progress[cardKey(card.word)]?.due ?? 0;
}

export function pickNextCard(
  group                 ,
  progress              ,
  now = Date.now()
)             {
  const due = group
    .filter(c => {
      const d = getCardDue(c, progress);
      return d > 0 && d <= now;
    })
    .sort((a, b) => getCardDue(a, progress) - getCardDue(b, progress));
  const fresh = group.filter(c => getCardDue(c, progress) === 0);
  const current = due[0] ?? fresh[0] ?? null;
  const nextDue = current
    ? Infinity
    : group.reduce((time, c) => {
        const d = getCardDue(c, progress);
        return d > 0 ? Math.min(time, d) : time;
      }, Infinity);
  return { current, due, fresh, nextDue };
}

function isAsciiWordChar(ch                    )          {
  return Boolean(ch && /[A-Za-z0-9]/.test(ch));
}

function findPhraseRanges(text        , phrase        )                          {
  const target = phrase.trim();
  if (!target) return [];
  const lowerText = text.toLowerCase();
  const lowerTarget = target.toLowerCase();
  const checkStart = isAsciiWordChar(target[0]);
  const checkEnd = isAsciiWordChar(target[target.length - 1]);

  const strictRanges                          = [];
  const looseRanges                          = [];

  let from = 0;
  while (from <= lowerText.length - lowerTarget.length) {
    const idx = lowerText.indexOf(lowerTarget, from);
    if (idx === -1) break;
    const end = idx + lowerTarget.length;
    looseRanges.push([idx, end]);
    const startOk = !checkStart || !isAsciiWordChar(text[idx - 1]);
    const endOk = !checkEnd || !isAsciiWordChar(text[end]);
    if (startOk && endOk) {
      strictRanges.push([idx, end]);
    }
    from = end;
  }

  return strictRanges.length > 0 ? strictRanges : looseRanges;
}

/**
 * 将例句按 highlights（支持单词、连续词组与不连续词组）切分为加粗与普通文本片段。
 */
export function highlightText(text        , highlights                   )                {
  if (!text) return [];
  const phrases = [...highlights].map(p => p.trim()).filter(Boolean).sort((a, b) => b.length - a.length);
  if (phrases.length === 0) return [{ text, bold: false }];

  const rawRanges                          = [];
  for (const phrase of phrases) {
    rawRanges.push(...findPhraseRanges(text, phrase));
  }
  if (rawRanges.length === 0) return [{ text, bold: false }];

  rawRanges.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
  const merged                          = [];
  for (const [start, end] of rawRanges) {
    const last = merged[merged.length - 1];
    if (!last || start > last[1]) {
      merged.push([start, end]);
    } else if (end > last[1]) {
      last[1] = end;
    }
  }

  const segments                = [];
  let cursor = 0;
  for (const [start, end] of merged) {
    if (start > cursor) {
      segments.push({ text: text.slice(cursor, start), bold: false });
    }
    segments.push({ text: text.slice(start, end), bold: true });
    cursor = end;
  }
  if (cursor < text.length) {
    segments.push({ text: text.slice(cursor), bold: false });
  }
  return segments;
}

export function buildCardView(card      , language              )           {
  const phonetic = card.phonetic?.trim() ?? '';
  const rule = language.phonetic;
  const hidePhonetic = !phonetic || Boolean(rule?.hideWhenSame && phonetic === card.word);
  const phoneticText = phonetic
    ? rule?.wrap
      ? `${rule.wrap[0]}${phonetic}${rule.wrap[1]}`
      : phonetic
    : '';

  const examples                = (card.examples ?? []).map(ex => ({
    segments: highlightText(ex.text, ex.highlights),
    translation: ex.translation ?? '',
    source: ex.source ?? ''
  }));

  return {
    phoneticText,
    hidePhonetic,
    senses: card.senses,
    memory: card.memory ?? '',
    examples,
    units: card.units
  };
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/modules/deck.ts