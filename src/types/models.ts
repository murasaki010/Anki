/**
 * Layer 0 · 纯领域模型
 * 语种无关、存储通道无关、UI 无关；词书静态内容与学习进度动态状态彻底分离。
 */

/** 音标 / 注音的展示与朗读规则（由词书 JSON 声明） */
export interface PhoneticRule {
  /** 展示包裹符，如英语 ['/', '/']；缺省原样展示 */
  wrap?: readonly [prefix: string, suffix: string];
  /** 当 phonetic 与 word 完全相同时隐藏（如日语纯假名词） */
  hideWhenSame?: boolean;
  /** TTS 朗读来源：默认 'word'；'phonetic' 表示优先读注音（如日语假名） */
  speakSource?: 'word' | 'phonetic';
  /** 朗读注音前需剔除的占位字符（如日语 '～'） */
  stripChars?: string;
}

/** 语言描述：完全暴露给词书 JSON，核心层零硬编码 */
export interface LanguageSpec {
  /** 语言主键（推荐 BCP-47 主标签，如 'en'、'ja'、'fr'） */
  code: string;
  /** 界面展示名（如 '英语'、'日语'、'法语'） */
  name: string;
  /** TTS / 区域码（如 'en-GB'、'ja-JP'），缺省回退到 code */
  locale?: string;
  /** 音标 / 注音的展示与朗读策略 */
  phonetic?: PhoneticRule;
}

/** 单条释义（前端将 pos 与 meaning 渲染在同一行，不再单独拆出词性标签） */
export interface Sense {
  pos?: string;
  meaning: string;
}

/** 例句（融合搭配/词组用法，highlights 必选，支持加粗单词与词组） */
export interface Example {
  /** 例句正文 */
  text: string;
  /** 本句需加粗高亮的单词或词组片段（至少一项，支持连续与不连续词组） */
  highlights: string[];
  /** 可选：例句译文或搭配说明 */
  translation?: string;
  /** 可选：例句来源标识（如 Tatoeba ID:author） */
  source?: string;
}

/** 词卡实体（纯静态词条内容 + 词书勘误标记） */
export interface Card {
  word: string;
  senses: Sense[];
  units: string[];
  phonetic?: string;
  memory?: string;
  examples?: Example[];
  /** 词条内容勘误标记，随词书 JSON 保存以便后续修订 */
  bug?: boolean;
}

/** 词书聚合根（对应单本 <book>.json，几乎只读，仅在标 bug 或导入修订时写回） */
export interface Book {
  id: string;
  name: string;
  language: LanguageSpec;
  license?: string;
  cards: Card[];
}

/** 单卡 SRS 复习状态 */
export interface ReviewState {
  /** 下次到期时间戳（ms）；0 或缺省表示未学习 */
  due: number;
  /** 当前复习间隔（天） */
  interval: number;
}

/** 单本词书的学习进度映射（key 为归一化后的词条主键） */
export type BookProgress = Record<string, ReviewState>;

/** 动态学习进度文档（对应独立的 progress.json，按词书 ID 隔离） */
export interface ProgressStore {
  books: Record<string, BookProgress>;
}
