// Тема оформления: светлая или тёмная. Подключается в <head>, чтобы страница не мигала.
(function () {
  const KEY = 'jc-theme';
  function preferred() {
    const saved = localStorage.getItem(KEY);
    if (saved === 'light' || saved === 'dark') return saved;
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  function apply(theme) {
    document.documentElement.setAttribute('data-bs-theme', theme);
    document.querySelectorAll('.jc-theme-btn').forEach(b => {
      b.textContent = theme === 'dark' ? '☀️' : '🌙';
      b.title = theme === 'dark' ? 'Светлая тема' : 'Тёмная тема';
    });
  }
  window.JCTheme = {
    get: () => document.documentElement.getAttribute('data-bs-theme') || 'light',
    toggle() { const t = this.get() === 'dark' ? 'light' : 'dark'; localStorage.setItem(KEY, t); apply(t); },
    refresh() { apply(this.get()); },
  };
  apply(preferred());
  document.addEventListener('click', (e) => { if (e.target.closest('.jc-theme-btn')) { e.preventDefault(); window.JCTheme.toggle(); } });
  document.addEventListener('DOMContentLoaded', () => window.JCTheme.refresh());
})();
