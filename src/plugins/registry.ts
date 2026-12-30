/**
 * Layer 2.5 · 插件宿主与扩展契约
 * 非核心能力（自动播放、勘误清单、词书与进度管理，及自定义进度表述）均以插件形式挂载。
 */
import type { Book, Card, LanguageSpec, ProgressStore } from '../types/models.js';
import type { CatalogEntry } from '../storage/catalog.js';
import type { PersistenceChannel } from '../storage/bookStore.js';
import type { BookProgressStats } from '../modules/progress.js';

const PLUGIN_PREF_PREFIX = 'yukar.anki.plugin.';

export interface PluginContext {
  getLanguage(): LanguageSpec | null;
  getBook(): Book | null;
  getBookMeta(): CatalogEntry | null;
  getBookChannel(): PersistenceChannel;
  getProgress(): ProgressStore;
  getProgressChannel(): PersistenceChannel;
  getCurrentCard(): Card | null;
  speakCurrent(): void;
  persistCurrentBook(): Promise<void>;
  replaceProgress(store: ProgressStore, channel?: PersistenceChannel): Promise<void>;
  loadExternalBook(book: Book, fileName: string, channel: PersistenceChannel): Promise<void>;
  refreshView(preferredUnit?: string): void;
  focusWord(): void;
  showNotice(message: string): void;
  /** 卡片右上角插件按钮槽位 */
  cardSlot: HTMLElement;
  /** 设置面板动作按钮区（以分割线分隔，如勘误清单、管理词书） */
  actionSlot: HTMLElement;
  /** 设置面板「插件」分割栏（如自动播放发音开关） */
  pluginSlot: HTMLElement;
  getPref<T>(key: string, fallback: T): T;
  setPref<T>(key: string, value: T): void;
}

export interface AnkiPlugin {
  readonly id: string;
  readonly name: string;
  setup(ctx: PluginContext): void;
  onCardRender?(card: Card | null): void;
  onCardChange?(card: Card | null): void;
  onBookLoad?(book: Book | null, meta: CatalogEntry | null, channel: PersistenceChannel): void;
  onSettingsOpen?(): void;
  /** 可选：覆写词表学习进度的默认表述（4/2/9）；返回 true 表示已接管渲染 */
  renderProgressSummary?(container: HTMLElement, stats: BookProgressStats): boolean;
}

export function readPluginPref<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(`${PLUGIN_PREF_PREFIX}${key}`);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

export function writePluginPref<T>(key: string, value: T): void {
  try {
    localStorage.setItem(`${PLUGIN_PREF_PREFIX}${key}`, JSON.stringify(value));
  } catch {
    /* storage disabled */
  }
}

export class PluginHost {
  private readonly plugins: AnkiPlugin[] = [];

  register(plugin: AnkiPlugin): void {
    if (this.plugins.some(p => p.id === plugin.id)) {
      throw Error(`Duplicate plugin id: ${plugin.id}`);
    }
    this.plugins.push(plugin);
  }

  setupAll(ctx: PluginContext): void {
    for (const plugin of this.plugins) {
      plugin.setup(ctx);
    }
  }

  emitCardRender(card: Card | null): void {
    for (const plugin of this.plugins) {
      plugin.onCardRender?.(card);
    }
  }

  emitCardChange(card: Card | null): void {
    for (const plugin of this.plugins) {
      plugin.onCardChange?.(card);
    }
  }

  emitBookLoad(book: Book | null, meta: CatalogEntry | null, channel: PersistenceChannel): void {
    for (const plugin of this.plugins) {
      plugin.onBookLoad?.(book, meta, channel);
    }
  }

  emitSettingsOpen(): void {
    for (const plugin of this.plugins) {
      plugin.onSettingsOpen?.();
    }
  }

  renderProgressSummary(container: HTMLElement, stats: BookProgressStats): boolean {
    for (let i = this.plugins.length - 1; i >= 0; i--) {
      if (this.plugins[i].renderProgressSummary?.(container, stats) === true) {
        return true;
      }
    }
    return false;
  }
}
