/**
 * Layer 2 · SRS 评分记录、进度统计与语言/词书偏好
 * 评分只更新动态 BookProgress（写入 progress.json），不修改静态词书 Card。
 */
import type { BookProgress, Card } from '../types/models.js';
import { cardKey, getCardDue } from './deck.js';

export const MINUTE_MS = 60_000;
export const DAY_MS = 1440 * MINUTE_MS;

export interface GradeOption {
  readonly label: string;
  readonly delay: number;
}

export const GRADES: readonly GradeOption[] = [
  { label: '1min', delay: MINUTE_MS },
  { label: '10min', delay: 10 * MINUTE_MS },
  { label: '1day', delay: DAY_MS },
  { label: '4day', delay: 4 * DAY_MS }
];

export interface ProgressSlice {
  id: 'fresh' | 'overdue' | 'within1m' | 'within10m' | 'within1d' | 'over1d';
  label: string;
  count: number;
  colorStart: string;
  colorEnd: string;
}

export interface BookProgressStats {
  total: number;
  learned: number;
  fresh: number;
  overdue: number;
  slices: ProgressSlice[];
}

export interface BookSelection {
  bookId: string;
  unit: string;
}

const PREF_PREFIX = 'yukar.anki.pref.v3.';
const LANGUAGE_PREF_KEY = `${PREF_PREFIX}language`;

export function recordGrade(
  progress: BookProgress,
  word: string,
  gradeIndex: number,
  now = Date.now()
): void {
  const { delay } = GRADES[gradeIndex];
  progress[cardKey(word)] = {
    due: now + delay,
    interval: Math.floor(delay / DAY_MS)
  };
}

/**
 * 统计整本词书的学习进度分布：
 * - learned：已学过（due > 0）
 * - overdue：当前待复习（0 < due <= now）
 * - total：总词数
 * 环状图仍按到期 / 剩余复习时长 5 档渐变 + 未学习灰色着色。
 */
export function computeBookProgress(
  cards: readonly Card[],
  progress: BookProgress,
  now = Date.now()
): BookProgressStats {
  let fresh = 0;
  let overdue = 0;
  let within1m = 0;
  let within10m = 0;
  let within1d = 0;
  let over1d = 0;

  for (const card of cards) {
    const due = getCardDue(card, progress);
    if (due === 0) {
      fresh++;
    } else if (due <= now) {
      overdue++;
    } else {
      const remaining = due - now;
      if (remaining <= MINUTE_MS) within1m++;
      else if (remaining <= 10 * MINUTE_MS) within10m++;
      else if (remaining <= DAY_MS) within1d++;
      else over1d++;
    }
  }

  const slices: ProgressSlice[] = [
    { id: 'overdue', label: '待复习 · 已到期', count: overdue, colorStart: '#d9534f', colorEnd: '#e66e4c' },
    { id: 'within1m', label: '待复习 · ≤1分钟', count: within1m, colorStart: '#e87e3c', colorEnd: '#f09c48' },
    { id: 'within10m', label: '待复习 · ≤10分钟', count: within10m, colorStart: '#eab243', colorEnd: '#d9c854' },
    { id: 'within1d', label: '待复习 · ≤1天', count: within1d, colorStart: '#5dbb89', colorEnd: '#359c76' },
    { id: 'over1d', label: '待复习 · >1天', count: over1d, colorStart: '#1f7a60', colorEnd: '#115241' },
    { id: 'fresh', label: '未学习', count: fresh, colorStart: '#cfd8d3', colorEnd: '#bcc8c2' }
  ];

  const total = cards.length;
  return {
    total,
    learned: total - fresh,
    fresh,
    overdue,
    slices
  };
}

export function loadLanguagePreference(
  urlLang: string | null,
  availableCodes: readonly string[]
): string {
  const cleanUrl = urlLang?.trim();
  if (cleanUrl && availableCodes.includes(cleanUrl)) return cleanUrl;
  try {
    const saved = localStorage.getItem(LANGUAGE_PREF_KEY);
    if (saved && availableCodes.includes(saved)) return saved;
  } catch {
    /* storage disabled */
  }
  return availableCodes[0] ?? '';
}

export function saveLanguagePreference(langCode: string): void {
  if (!langCode) return;
  try {
    localStorage.setItem(LANGUAGE_PREF_KEY, langCode);
  } catch {
    /* storage disabled */
  }
}

export function loadBookSelection(langCode: string): BookSelection {
  if (!langCode) return { bookId: '', unit: '' };
  try {
    const raw = localStorage.getItem(`${PREF_PREFIX}selection.${langCode}`);
    if (!raw) return { bookId: '', unit: '' };
    const parsed = JSON.parse(raw) as Partial<BookSelection>;
    return {
      bookId: typeof parsed.bookId === 'string' ? parsed.bookId : '',
      unit: typeof parsed.unit === 'string' ? parsed.unit : ''
    };
  } catch {
    return { bookId: '', unit: '' };
  }
}

export function saveBookSelection(langCode: string, bookId: string, unit: string): void {
  if (!langCode) return;
  try {
    localStorage.setItem(`${PREF_PREFIX}selection.${langCode}`, JSON.stringify({ bookId, unit }));
    localStorage.setItem(LANGUAGE_PREF_KEY, langCode);
  } catch {
    /* storage disabled */
  }
}
