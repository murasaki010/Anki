/**
 * 插件 · 词条勘误（Bug）标记与勘误清单
 * 卡片右上角挂载勘误按钮（写回静态 <book>.json 的 card.bug）；
 * 设置面板动作区挂载简洁的「勘误清单」按钮，点击打开子弹窗查看当前词书的全部勘误词条。
 */
import type { Card } from '../types/models.js';
import type { AnkiPlugin, PluginContext } from './registry.js';

export function collectBugCards(cards: readonly Card[]): Card[] {
  return cards.filter(c => c.bug === true);
}

export function createBugMarkerPlugin(): AnkiPlugin {
  let ctx: PluginContext | null = null;
  let marksBox: HTMLDivElement | null = null;
  let bugBtn: HTMLButtonElement | null = null;
  let countBadge: HTMLSpanElement | null = null;
  let dialogEl: HTMLDialogElement | null = null;
  let dialogTitle: HTMLElement | null = null;
  let listEl: HTMLUListElement | null = null;

  function renderCardButton(card: Card | null): void {
    if (!marksBox || !bugBtn) return;
    marksBox.hidden = !card;
    if (!card) return;
    const active = card.bug === true;
    bugBtn.setAttribute('aria-pressed', String(active));
    bugBtn.title = active ? '取消勘误标记' : '标记词条有误（Bug）';
  }

  function renderList(): void {
    const cards = ctx?.getBook()?.cards ?? [];
    const bugs = collectBugCards(cards);
    if (countBadge) {
      countBadge.textContent = bugs.length > 0 ? String(bugs.length) : '';
      countBadge.hidden = bugs.length === 0;
    }
    if (dialogTitle) {
      dialogTitle.textContent = `勘误清单（${bugs.length}）`;
    }
    if (!listEl) return;
    const fragment = document.createDocumentFragment();
    for (const card of bugs) {
      const row = document.createElement('li');
      row.textContent = card.word;
      const units = document.createElement('small');
      units.textContent = card.units.join(' · ');
      row.append(units);
      fragment.append(row);
    }
    listEl.replaceChildren(fragment);
  }

  function ensureDialog(): HTMLDialogElement {
    if (dialogEl) return dialogEl;
    dialogEl = document.createElement('dialog');
    dialogEl.className = 'subdialog';
    dialogEl.setAttribute('aria-label', '勘误清单');

    const panel = document.createElement('div');
    panel.className = 'panel';

    const header = document.createElement('div');
    header.className = 'panel-title';
    dialogTitle = document.createElement('strong');
    dialogTitle.textContent = '勘误清单';
    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'icon-close';
    closeBtn.setAttribute('aria-label', '关闭勘误清单');
    closeBtn.textContent = '×';
    closeBtn.onclick = () => dialogEl?.close();
    header.append(dialogTitle, closeBtn);

    listEl = document.createElement('ul');
    listEl.id = 'markList';

    panel.append(header, listEl);
    dialogEl.append(panel);
    dialogEl.onclick = event => {
      if (event.target === dialogEl) dialogEl?.close();
    };
    document.body.append(dialogEl);
    return dialogEl;
  }

  return {
    id: 'bug-marker',
    name: '词条勘误',

    setup(context: PluginContext): void {
      ctx = context;

      marksBox = document.createElement('div');
      marksBox.id = 'marks';
      marksBox.hidden = true;

      bugBtn = document.createElement('button');
      bugBtn.type = 'button';
      bugBtn.id = 'bug';
      bugBtn.setAttribute('aria-label', '词条有误（Bug）');
      bugBtn.setAttribute('aria-pressed', 'false');
      bugBtn.innerHTML =
        '<svg viewBox="0 0 24 24" aria-hidden="true">' +
        '<path d="M10.4 4a1.85 1.85 0 0 1 3.2 0l8.1 14a1.85 1.85 0 0 1-1.6 2.8H3.9A1.85 1.85 0 0 1 2.3 18Z"/>' +
        '<path d="M12 9v5m0 3v.1"/>' +
        '</svg>';
      bugBtn.onclick = event => {
        const card = ctx?.getCurrentCard();
        if (!card || !ctx) return;
        if (card.bug) delete card.bug;
        else card.bug = true;
        renderCardButton(card);
        renderList();
        void ctx.persistCurrentBook();
        if ((event as MouseEvent).detail) ctx.focusWord();
      };

      marksBox.append(bugBtn);
      ctx.cardSlot.append(marksBox);

      const actionBtn = document.createElement('button');
      actionBtn.type = 'button';
      actionBtn.className = 'settings-action-btn';

      const label = document.createElement('span');
      label.textContent = '勘误清单';

      const trailing = document.createElement('span');
      trailing.className = 'settings-action-meta';
      countBadge = document.createElement('span');
      countBadge.className = 'action-badge';
      countBadge.hidden = true;
      const chevron = document.createElement('span');
      chevron.className = 'action-chevron';
      chevron.setAttribute('aria-hidden', 'true');
      chevron.textContent = '›';
      trailing.append(countBadge, chevron);

      actionBtn.append(label, trailing);
      actionBtn.onclick = () => {
        const dlg = ensureDialog();
        renderList();
        dlg.showModal();
      };
      ctx.actionSlot.append(actionBtn);
    },

    onCardRender(card: Card | null): void {
      renderCardButton(card);
    },

    onBookLoad(): void {
      renderList();
    },

    onSettingsOpen(): void {
      renderList();
    }
  };
}
