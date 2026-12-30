/**
 * Layer 1 · 词书目录存储
 * 读取 decks/manifest.json 维护各词书元数据与动态语种列表。
 */
                                                             

export const MANIFEST_FORMAT = 'yukar.anki.manifest.v3'         ;

                                                                  

                               
             
               
                            
               
                     
                    
                    
                  
 

                                  
                                 
                        
 

function validateCatalogLanguage(raw         )                  {
  if (!raw || typeof raw !== 'object') {
    throw Error('词书目录条目缺少 language 对象（需包含 code 与 name）。');
  }
  const obj = raw                           ;
  const code = typeof obj.code === 'string' ? obj.code.trim() : '';
  const name = typeof obj.name === 'string' ? obj.name.trim() : '';
  if (!code || !name) {
    throw Error('词书目录条目的 language.code 与 language.name 不能为空。');
  }
  return { code, name };
}

export function validateManifest(raw         )                 {
  if (!raw || typeof raw !== 'object') {
    throw Error('词书目录 manifest.json 格式无效。');
  }
  const obj = raw                            ;
  if (obj.format !== MANIFEST_FORMAT || !Array.isArray(obj.books)) {
    throw Error(`词书目录格式不匹配，需要 ${MANIFEST_FORMAT}。`);
  }
  return obj.books.map(item => {
    if (
      !item ||
      typeof item !== 'object' ||
      typeof item.id !== 'string' ||
      !item.id.trim() ||
      typeof item.name !== 'string' ||
      !item.name.trim() ||
      typeof item.file !== 'string' ||
      !item.file.trim()
    ) {
      throw Error('词书目录中包含无效条目。');
    }
    const entry               = {
      id: item.id.trim(),
      name: item.name.trim(),
      language: validateCatalogLanguage((item                          ).language),
      file: item.file.trim(),
      cardCount: Number.isInteger(item.cardCount) ? item.cardCount : 0,
      unitCount: Number.isInteger(item.unitCount) ? item.unitCount : 0
    };
    if (Array.isArray(item.aliases)) {
      const aliases = item.aliases
        .filter((a)              => typeof a === 'string')
        .map(a => a.trim())
        .filter(Boolean);
      if (aliases.length > 0) entry.aliases = aliases;
    }
    return entry;
  });
}

export async function loadCatalog(manifestUrl = './decks/manifest.json')                          {
  const response = await fetch(manifestUrl, { cache: 'no-store' });
  if (!response.ok) {
    throw Error(`无法加载词书目录（HTTP ${response.status}）。`);
  }
  return validateManifest(await response.json());
}

export function listLanguages(catalog                         )                    {
  const map = new Map                         ();
  for (const book of catalog) {
    if (!map.has(book.language.code)) {
      map.set(book.language.code, book.language);
    }
  }
  return [...map.values()];
}

export function booksByLanguage(catalog                         , langCode        )                 {
  return catalog.filter(book => book.language.code === langCode);
}

export function findBookMeta(catalog                         , id        )                           {
  return catalog.find(book => book.id === id);
}

export function defaultBookId(catalog                         , langCode        )         {
  return booksByLanguage(catalog, langCode)[0]?.id ?? '';
}

export function resolveDirectBookId(
  catalog                         ,
  langCode        ,
  param               
)         {
  const key = param?.trim();
  if (!key) return '';
  const scoped = booksByLanguage(catalog, langCode);
  const direct = scoped.find(b => b.id === key || b.aliases?.includes(key));
  if (direct) return direct.id;
  const fallback = catalog.find(b => b.id === key || b.aliases?.includes(key));
  return fallback?.id ?? '';
}

export function upsertLocalBookMeta(
  catalog                ,
  book      ,
  fileName        
)               {
  const unitCount = new Set(book.cards.flatMap(card => card.units)).size;
  const meta               = {
    id: book.id,
    name: book.name,
    language: { code: book.language.code, name: book.language.name },
    file: fileName,
    cardCount: book.cards.length,
    unitCount,
    local: true
  };
  const index = catalog.findIndex(item => item.id === book.id);
  if (index >= 0) {
    catalog[index] = meta;
  } else {
    catalog.push(meta);
  }
  return meta;
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/storage/catalog.ts