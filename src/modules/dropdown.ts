/**
 * Layer 2 · 跨平台一致的自定义下拉框组件（Windows 网页风格）
 * 彻底替代 macOS / iOS 原生 <select> 弹出选择器，在所有平台上提供一致的
 * 下拉列表定位、滚动、高亮与键盘导航体验。
 */

export interface DropdownOption {
  value: string;
  label: string;
}

export interface Dropdown {
  readonly id: string;
  value: string;
  onchange: ((value: string) => void) | null;
  setOptions(options: readonly DropdownOption[], preferredValue?: string): string;
  open(): void;
  close(restoreFocus?: boolean): void;
  isOpen(): boolean;
}

const CHEVRON_SVG =
  '<svg class="dropdown-chevron" viewBox="0 0 12 12" aria-hidden="true">' +
  '<path d="M2.2 4.2 6 8l3.8-3.8" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>' +
  '</svg>';

let activeDropdown: Dropdown | null = null;
let globalListenersAttached = false;

export function closeActiveDropdown(restoreFocus = false): void {
  activeDropdown?.close(restoreFocus);
}

export function hasActiveDropdown(): boolean {
  return activeDropdown !== null;
}

function ensureGlobalListeners(): void {
  if (globalListenersAttached || typeof document === 'undefined') return;
  globalListenersAttached = true;

  document.addEventListener(
    'pointerdown',
    event => {
      if (!activeDropdown) return;
      const target = event.target as Node | null;
      const root = document.getElementById(activeDropdown.id)?.closest('.dropdown');
      if (root && target && root.contains(target)) return;
      activeDropdown.close(false);
    },
    true
  );

  document.addEventListener(
    'keydown',
    event => {
      if (!activeDropdown) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        activeDropdown.close(true);
      }
    },
    true
  );

  if (typeof window !== 'undefined') {
    window.addEventListener('resize', () => closeActiveDropdown(false));
  }
}

export function createDropdown(
  container: HTMLElement,
  id: string,
  initialOptions: readonly DropdownOption[] = []
): Dropdown {
  ensureGlobalListeners();

  container.classList.add('dropdown');
  container.replaceChildren();

  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.id = id;
  trigger.className = 'dropdown-trigger';
  trigger.setAttribute('role', 'combobox');
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', `${id}-listbox`);

  const labelEl = document.createElement('span');
  labelEl.className = 'dropdown-text';

  const iconWrap = document.createElement('span');
  iconWrap.className = 'dropdown-arrow';
  iconWrap.innerHTML = CHEVRON_SVG;

  trigger.append(labelEl, iconWrap);

  const menu = document.createElement('ul');
  menu.id = `${id}-listbox`;
  menu.className = 'dropdown-menu';
  menu.setAttribute('role', 'listbox');
  menu.hidden = true;

  container.append(trigger, menu);

  let options: DropdownOption[] = [];
  let currentValue = '';
  let activeIndex = -1;
  let openState = false;
  let changeHandler: ((value: string) => void) | null = null;

  function renderLabel(): void {
    const selected = options.find(opt => opt.value === currentValue);
    labelEl.textContent = selected ? selected.label : '';
  }

  function highlight(index: number, scroll = true): void {
    if (!options.length) {
      activeIndex = -1;
      return;
    }
    const clamped = Math.max(0, Math.min(options.length - 1, index));
    activeIndex = clamped;
    const items = menu.children;
    for (let i = 0; i < items.length; i++) {
      const li = items[i] as HTMLElement;
      const isActive = i === clamped;
      li.dataset.active = isActive ? 'true' : 'false';
      if (isActive && scroll && typeof li.scrollIntoView === 'function') {
        li.scrollIntoView({ block: 'nearest' });
      }
    }
  }

  function positionMenu(): void {
    if (typeof window === 'undefined') return;
    const rect = trigger.getBoundingClientRect();
    const gap = 2;
    const margin = 10;
    const spaceBelow = window.innerHeight - rect.bottom - margin;
    const spaceAbove = rect.top - margin;
    const flipUp = spaceBelow < 160 && spaceAbove > spaceBelow;
    const maxHeight = Math.max(96, Math.min(260, flipUp ? spaceAbove - gap : spaceBelow - gap));

    menu.style.left = `${Math.round(rect.left)}px`;
    menu.style.width = `${Math.round(rect.width)}px`;
    menu.style.maxHeight = `${Math.round(maxHeight)}px`;

    if (flipUp) {
      menu.style.top = '';
      menu.style.bottom = `${Math.round(window.innerHeight - rect.top + gap)}px`;
    } else {
      menu.style.bottom = '';
      menu.style.top = `${Math.round(rect.bottom + gap)}px`;
    }
  }

  function selectIndex(index: number): void {
    const opt = options[index];
    if (!opt) return;
    const changed = opt.value !== currentValue;
    currentValue = opt.value;
    renderLabel();
    syncSelectedState();
    api.close(true);
    if (changed) changeHandler?.(currentValue);
  }

  function syncSelectedState(): void {
    const items = menu.children;
    for (let i = 0; i < items.length; i++) {
      const li = items[i] as HTMLElement;
      const selected = options[i]?.value === currentValue;
      li.setAttribute('aria-selected', selected ? 'true' : 'false');
    }
  }

  function renderOptions(): void {
    const frag = document.createDocumentFragment();
    options.forEach((opt, idx) => {
      const li = document.createElement('li');
      li.className = 'dropdown-option';
      li.setAttribute('role', 'option');
      li.setAttribute('aria-selected', opt.value === currentValue ? 'true' : 'false');
      li.dataset.value = opt.value;
      li.textContent = opt.label;
      li.onmouseenter = () => highlight(idx, false);
      li.onmousedown = event => {
        event.preventDefault();
      };
      li.onclick = () => selectIndex(idx);
      frag.append(li);
    });
    menu.replaceChildren(frag);
  }

  const api: Dropdown = {
    id,

    get value(): string {
      return currentValue;
    },

    set value(next: string) {
      if (options.some(opt => opt.value === next)) {
        currentValue = next;
      } else if (options.length > 0) {
        currentValue = options[0].value;
      } else {
        currentValue = '';
      }
      renderLabel();
      syncSelectedState();
    },

    get onchange(): ((value: string) => void) | null {
      return changeHandler;
    },

    set onchange(fn: ((value: string) => void) | null) {
      changeHandler = fn;
    },

    setOptions(nextOptions: readonly DropdownOption[], preferredValue?: string): string {
      options = nextOptions.map(opt => ({ value: opt.value, label: opt.label }));
      const target = preferredValue !== undefined ? preferredValue : currentValue;
      if (options.some(opt => opt.value === target)) {
        currentValue = target;
      } else {
        currentValue = options[0]?.value ?? '';
      }
      renderOptions();
      renderLabel();
      if (openState) {
        positionMenu();
        const idx = options.findIndex(opt => opt.value === currentValue);
        highlight(idx >= 0 ? idx : 0, true);
      }
      return currentValue;
    },

    open(): void {
      if (openState || options.length === 0) return;
      if (activeDropdown && activeDropdown !== api) {
        activeDropdown.close(false);
      }
      openState = true;
      activeDropdown = api;
      trigger.setAttribute('aria-expanded', 'true');
      menu.hidden = false;
      positionMenu();
      const idx = options.findIndex(opt => opt.value === currentValue);
      highlight(idx >= 0 ? idx : 0, true);
    },

    close(restoreFocus = false): void {
      if (!openState) return;
      openState = false;
      if (activeDropdown === api) activeDropdown = null;
      trigger.setAttribute('aria-expanded', 'false');
      menu.hidden = true;
      activeIndex = -1;
      if (restoreFocus) trigger.focus({ preventScroll: true });
    },

    isOpen(): boolean {
      return openState;
    }
  };

  trigger.onclick = () => {
    if (openState) api.close(false);
    else api.open();
  };

  trigger.onkeydown = event => {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (!openState) api.open();
      else highlight(activeIndex + 1, true);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      if (!openState) api.open();
      else highlight(activeIndex - 1, true);
    } else if (event.key === 'Home' && openState) {
      event.preventDefault();
      highlight(0, true);
    } else if (event.key === 'End' && openState) {
      event.preventDefault();
      highlight(options.length - 1, true);
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      if (!openState) api.open();
      else if (activeIndex >= 0) selectIndex(activeIndex);
    } else if (event.key === 'Tab' && openState) {
      api.close(false);
    }
  };

  const scrollHost = container.closest('dialog');
  scrollHost?.addEventListener('scroll', () => {
    if (openState) api.close(false);
  });

  if (initialOptions.length > 0) {
    api.setOptions(initialOptions, initialOptions[0].value);
  }

  return api;
}
