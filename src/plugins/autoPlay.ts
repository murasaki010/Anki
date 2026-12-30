/**
 * 插件 · 自动播放发音开关
 * 归类在设置面板的「插件」分割栏中；开启后每次切到下一个词卡时自动朗读。
 */
import type { Card } from '../types/models.js';
import type { AnkiPlugin, PluginContext } from './registry.js';

const PREF_KEY = 'autoPlay.enabled';

export function createAutoPlayPlugin(): AnkiPlugin {
  let ctx: PluginContext | null = null;
  let enabled = false;

  return {
    id: 'auto-play',
    name: '自动播放发音',

    setup(context: PluginContext): void {
      ctx = context;
      enabled = ctx.getPref<boolean>(PREF_KEY, false);

      const row = document.createElement('label');
      row.className = 'plugin-toggle';

      const text = document.createElement('span');
      text.textContent = '遇到下一个词自动播放发音';

      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.id = 'plugin-autoplay';
      checkbox.checked = enabled;
      checkbox.onchange = () => {
        enabled = checkbox.checked;
        ctx?.setPref(PREF_KEY, enabled);
      };

      row.append(text, checkbox);
      ctx.pluginSlot.append(row);
    },

    onCardChange(card: Card | null): void {
      if (enabled && card && ctx) {
        ctx.speakCurrent();
      }
    }
  };
}
