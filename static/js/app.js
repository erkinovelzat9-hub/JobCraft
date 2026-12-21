// Общие функции фронтенда JobCraft: запросы к API, навигация, подписи перечислений.
const JC = (() => {
  let enumsCache = null;
  let meCache;

  function getCookie(name) {
    const m = document.cookie.match(new RegExp('(?:^|; )' + name.replace(/[.$?*|{}()[\]\\/+^]/g, '\\$&') + '=([^;]*)'));
    return m ? decodeURIComponent(m[1]) : null;
  }

  async function api(method, url, body, opts = {}) {
    const headers = {};
    const csrf = getCookie('csrf_access_token');
    if (csrf && method !== 'GET') headers['X-CSRF-TOKEN'] = csrf;
    let payload = body;
    if (body !== undefined && !(body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
      payload = JSON.stringify(body);
    }
    const resp = await fetch(url, { method, headers, body: payload, credentials: 'same-origin' });
    let data = null;
    const text = await resp.text();
    try { data = text ? JSON.parse(text) : null; } catch { data = text; }
    if (!resp.ok) {
      if (resp.status === 401 && !opts.allow401) { location.href = '/?next=' + encodeURIComponent(location.pathname + location.search); }
      let detail = 'Ошибка ' + resp.status;
      let code = null;
      if (data && data.detail) {
        if (typeof data.detail === 'string') detail = data.detail;
        else if (data.detail.message) { detail = data.detail.message; code = data.detail.code || null; }
        else detail = JSON.stringify(data.detail);
      }
      if (resp.status === 429 && !(data && data.detail)) detail = 'Слишком много запросов, попробуйте позже';
      const err = new Error(detail); err.status = resp.status; err.code = code; err.data = data; throw err;
    }
    return data;
  }

  async function me() {
    if (meCache !== undefined) return meCache;
    try { meCache = await api('GET', '/api/auth/me', undefined, { allow401: true }); } catch { meCache = null; }
    return meCache;
  }

  async function requireUser(roles) {
    const user = await me();
    if (!user) { location.href = '/?next=' + encodeURIComponent(location.pathname + location.search); throw new Error('auth'); }
    if (roles && !roles.includes(user.role)) { location.href = '/dashboard'; throw new Error('role'); }
    return user;
  }

  async function enums() {
    if (!enumsCache) enumsCache = await api('GET', '/api/enums');
    return enumsCache;
  }

  function label(group, value) {
    if (!enumsCache || value == null) return value ?? '';
    return (enumsCache[group] && enumsCache[group][value]) || value;
  }

  function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function money(n) { return Number(n).toLocaleString('ru-RU', { maximumFractionDigits: 0 }); }

  function salary(min, max, currency) {
    const cur = currency || '';
    if (min && max) return `${money(min)} – ${money(max)} ${cur}`;
    if (min) return `от ${money(min)} ${cur}`;
    if (max) return `до ${money(max)} ${cur}`;
    return 'Зарплата не указана';
  }

  function date(value) { return value ? new Date(value).toLocaleDateString('ru-RU') : ''; }

  function alert(el, message, kind = 'danger') {
    el.className = `alert alert-${kind}`;
    el.textContent = message;
    el.classList.remove('d-none');
    el.scrollIntoView({ block: 'nearest' });
  }

  const STATUS_COLORS = {
    draft: 'secondary', moderation: 'warning text-dark', published: 'success', rejected: 'danger',
    hidden: 'secondary', archived: 'dark', sent: 'primary', viewed: 'info text-dark', invited: 'success', withdrawn: 'secondary',
  };
  function badge(group, value) {
    return `<span class="badge status-badge bg-${STATUS_COLORS[value] || 'secondary'}">${esc(label(group, value))}</span>`;
  }

  // Пункты меню для каждой роли. Ключ — имя страницы для подсветки.
  const NAV = {
    guest: [['vacancies', '/vacancies', 'Вакансии']],
    job_seeker: [
      ['vacancies', '/vacancies', 'Вакансии'],
      ['my-resumes', '/my/resumes', 'Мои резюме'],
      ['my-responses', '/my/responses', 'Мои отклики'],
      ['favorites', '/favorites', 'Избранное'],
      ['profile', '/profile', 'Профиль'],
    ],
    employer: [
      ['resumes', '/resumes', 'Резюме'],
      ['my-vacancies', '/my/vacancies', 'Мои вакансии'],
      ['employer-responses', '/employer/responses', 'Отклики'],
      ['favorites', '/favorites', 'Избранное'],
      ['profile', '/profile', 'Компания'],
    ],
    admin: [
      ['admin', '/admin', 'Модерация'],
      ['admin-users', '/admin/users', 'Пользователи'],
      ['admin-dirs', '/admin/directories', 'Справочники'],
      ['vacancies', '/vacancies', 'Вакансии'],
    ],
  };
  // Реализованные страницы; остальные пункты меню скрываются, пока страница не готова.
  const READY_PAGES = ['/dashboard', '/profile', '/my/resumes', '/my/vacancies', '/vacancies', '/resumes', '/my/responses', '/employer/responses', '/favorites', '/admin', '/admin/users', '/admin/directories'];
  function availablePages() { return READY_PAGES; }

  async function nav(active) {
    const user = await me();
    const items = NAV[user ? user.role : 'guest'].filter(([, href]) => READY_PAGES.includes(href));
    const links = items.map(([key, href, text]) =>
      `<li class="nav-item"><a class="nav-link${key === active ? ' active' : ''}" href="${href}">${text}</a></li>`).join('');
    const right = user
      ? `<span class="navbar-text text-light small me-3">${esc(user.email || user.phone)} · ${esc(label('role', user.role))}</span>
         <button class="btn btn-outline-light btn-sm" id="jc-logout">Выйти</button>`
      : `<a class="btn btn-outline-light btn-sm" href="/">Войти</a>`;
    const html = `
      <nav class="navbar navbar-expand-lg navbar-dark bg-dark mb-4">
        <div class="container">
          <a class="navbar-brand" href="/dashboard">JobCraft</a>
          <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#jc-nav"><span class="navbar-toggler-icon"></span></button>
          <div class="collapse navbar-collapse" id="jc-nav">
            <ul class="navbar-nav me-auto">${links}</ul>
            <div class="d-flex align-items-center flex-wrap gap-2">${right}</div>
          </div>
        </div>
      </nav>`;
    document.getElementById('nav').innerHTML = html;
    const btn = document.getElementById('jc-logout');
    if (btn) btn.onclick = async () => { await api('POST', '/api/auth/logout'); location.href = '/'; };
  }

  function options(map, selected, emptyText) {
    let html = emptyText !== undefined ? `<option value="">${esc(emptyText)}</option>` : '';
    for (const [value, text] of Object.entries(map)) {
      html += `<option value="${esc(value)}"${String(selected) === String(value) ? ' selected' : ''}>${esc(text)}</option>`;
    }
    return html;
  }

  function formData(form) {
    const data = {};
    for (const [k, v] of new FormData(form).entries()) {
      if (typeof v === 'string') data[k] = v.trim() === '' ? null : v.trim();
    }
    return data;
  }

  const dirCache = {};
  async function dir(name) {
    if (!dirCache[name]) dirCache[name] = await api('GET', '/api/directories/' + name);
    return dirCache[name];
  }
  async function dirOptions(name, selected, emptyText = 'Не выбрано') {
    const items = await dir(name);
    return options(Object.fromEntries(items.map(i => [i.id, i.name])), selected ?? '', emptyText);
  }

  function skillsHtml(skills) { return (skills || []).map(s => `<span class="tag">${esc(s)}</span>`).join(''); }

  function personName(p) { return [p.last_name, p.first_name, p.middle_name].filter(Boolean).join(' ') || 'Имя не указано'; }

  // Шаблон страницы: подключает меню и проверяет вход/роль.
  async function page(active, roles) {
    await enums();
    const user = roles === null ? await me() : await requireUser(roles);
    await nav(active);
    return user;
  }

  function qs(name) { return new URLSearchParams(location.search).get(name); }

  return { api, me, requireUser, enums, label, esc, salary, money, date, alert, badge, nav, availablePages, options, formData, qs, dir, dirOptions, skillsHtml, personName, page };
})();
