/**
 * 插件 · 自动播放发音开关
 * 归类在设置面板的「插件」分割栏中；开启后每次切到下一个词卡时自动朗读。
 */
                                               
                                                               

const PREF_KEY = 'autoPlay.enabled';

export function createAutoPlayPlugin()             {
  let ctx                       = null;
  let enabled = false;

  return {
    id: 'auto-play',
    name: '自动播放发音',

    setup(context               )       {
      ctx = context;
      enabled = ctx.getPref         (PREF_KEY, false);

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

    onCardChange(card             )       {
      if (enabled && card && ctx) {
        ctx.speakCurrent();
      }
    }
  };
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/plugins/autoPlay.ts