// Панель фильтров и пагинация для страниц поиска вакансий и резюме.
const Search = (() => {
  const MULTI = ['schedule', 'employment_type', 'experience'];

  async function renderFilters(container, { withIndustry = true } = {}) {
    const en = await JC.enums();
    const checks = (name, map) => Object.entries(map).map(([v, t]) => `
      <div class="form-check"><input class="form-check-input" type="checkbox" name="${name}" value="${v}" id="${name}-${v}">
      <label class="form-check-label small" for="${name}-${v}">${JC.esc(t)}</label></div>`).join('');
    container.innerHTML = `
      <button type="button" class="btn btn-outline-secondary w-100 d-lg-none mb-2" data-bs-toggle="collapse" data-bs-target="#filters-collapse">Фильтры</button>
      <div class="collapse d-lg-block" id="filters-collapse">
      <form id="filters" class="card jc-filters"><div class="card-body">
        <div class="mb-3"><label class="filter-title d-block">Город</label><select name="city_id" class="form-select form-select-sm">${await JC.dirOptions('cities', '', 'Любой')}</select></div>
        ${withIndustry ? `<div class="mb-3"><label class="filter-title d-block">Отрасль</label><select name="industry_id" class="form-select form-select-sm">${await JC.dirOptions('industries', '', 'Любая')}</select></div>` : ''}
        <div class="mb-3"><label class="filter-title d-block">Зарплата</label>
          <div class="input-group input-group-sm mb-1"><input name="salary_from" type="number" min="0" class="form-control" placeholder="от"><input name="salary_to" type="number" min="0" class="form-control" placeholder="до"></div>
          <select name="currency" class="form-select form-select-sm">${JC.options(en.currency, '', 'Любая валюта')}</select></div>
        <div class="mb-3"><label class="filter-title d-block">Ключевые навыки</label>
          <input name="skills" class="form-control form-control-sm" list="skills-dl" placeholder="через запятую"><datalist id="skills-dl"></datalist></div>
        <div class="mb-3"><div class="filter-title">Опыт работы</div>${checks('experience', en.experience)}</div>
        <div class="mb-3"><div class="filter-title">График</div>${checks('schedule', en.schedule)}</div>
        <div class="mb-3"><div class="filter-title">Тип занятости</div>${checks('employment_type', en.employment_type)}</div>
        <button class="btn btn-primary btn-sm w-100">Применить</button>
        <button type="button" class="btn btn-link btn-sm w-100" id="reset-filters">Сбросить</button>
      </div></form></div>`;
    document.getElementById('skills-dl').innerHTML = (await JC.dir('skills')).map(s => `<option value="${JC.esc(s.name)}">`).join('');
  }

  // Заполнить форму значениями из адресной строки
  function fromUrl(form, qInput, sortSelect) {
    const params = new URLSearchParams(location.search);
    for (const el of form.elements) {
      if (!el.name) continue;
      if (el.type === 'checkbox') el.checked = params.getAll(el.name).includes(el.value);
      else if (el.name === 'skills') el.value = params.getAll('skills').join(', ');
      else if (params.has(el.name)) el.value = params.get(el.name);
    }
    qInput.value = params.get('q') || '';
    sortSelect.value = params.get('sort') || 'date';
    return Number(params.get('page') || 1);
  }

  function toParams(form, qInput, sortSelect, page) {
    const params = new URLSearchParams();
    if (qInput.value.trim()) params.set('q', qInput.value.trim());
    for (const el of form.elements) {
      if (!el.name) continue;
      if (el.type === 'checkbox') { if (el.checked) params.append(el.name, el.value); }
      else if (el.name === 'skills') el.value.split(',').map(s => s.trim()).filter(Boolean).forEach(s => params.append('skills', s));
      else if (el.value) params.set(el.name, el.value);
    }
    if (sortSelect.value !== 'date') params.set('sort', sortSelect.value);
    if (page > 1) params.set('page', page);
    return params;
  }

  function pagination(container, page, pages, onPage) {
    if (pages <= 1) { container.innerHTML = ''; return; }
    const nums = [];
    for (let i = Math.max(1, page - 2); i <= Math.min(pages, page + 2); i++) nums.push(i);
    container.innerHTML = `<ul class="pagination justify-content-center flex-wrap">
      <li class="page-item ${page === 1 ? 'disabled' : ''}"><a class="page-link" href="#" data-p="${page - 1}">‹</a></li>
      ${nums.map(n => `<li class="page-item ${n === page ? 'active' : ''}"><a class="page-link" href="#" data-p="${n}">${n}</a></li>`).join('')}
      <li class="page-item ${page === pages ? 'disabled' : ''}"><a class="page-link" href="#" data-p="${page + 1}">›</a></li></ul>`;
    container.onclick = (e) => { const a = e.target.closest('a[data-p]'); if (a) { e.preventDefault(); onPage(Number(a.dataset.p)); } };
  }

  function plural(n) {
    const m10 = n % 10, m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return 'результат';
    if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return 'результата';
    return 'результатов';
  }

  // Общий цикл страницы поиска
  async function init({ endpoint, renderItem, emptyText, withIndustry }) {
    await renderFilters(document.getElementById('filters-box'), { withIndustry });
    const form = document.getElementById('filters');
    const qInput = document.getElementById('q');
    const sortSelect = document.getElementById('sort');
    let page = fromUrl(form, qInput, sortSelect);

    async function run(push = true) {
      const params = toParams(form, qInput, sortSelect, page);
      if (push) history.replaceState(null, '', location.pathname + (params.toString() ? '?' + params : ''));
      const list = document.getElementById('results');
      list.innerHTML = '<div class="text-center text-muted py-4">Загрузка…</div>';
      try {
        const data = await JC.api('GET', endpoint + '?' + params);
        document.getElementById('total').textContent = `Найдено ${data.total} ${plural(data.total)}`;
        list.innerHTML = data.items.length ? data.items.map(renderItem).join('') : `<div class="text-center text-muted py-5">${emptyText}</div>`;
        pagination(document.getElementById('pager'), data.page, data.pages, (p) => { page = p; run(); window.scrollTo(0, 0); });
      } catch (err) { list.innerHTML = `<div class="alert alert-danger">${JC.esc(err.message)}</div>`; }
    }

    form.onsubmit = (e) => { e.preventDefault(); page = 1; run(); };
    document.getElementById('search-form').onsubmit = (e) => { e.preventDefault(); page = 1; run(); };
    sortSelect.onchange = () => { page = 1; run(); };
    document.getElementById('reset-filters').onclick = () => { form.reset(); qInput.value = ''; page = 1; run(); };
    await run(false);
    return run;
  }

  // Кнопка «в избранное» — звёздочка
  function favButton(kind, id, active) {
    return `<button class="btn btn-sm ${active ? 'btn-warning' : 'btn-outline-warning'} fav-btn" data-kind="${kind}" data-id="${id}" data-active="${active ? 1 : 0}" title="Избранное">★</button>`;
  }

  document.addEventListener('click', async (e) => {
    const btn = e.target.closest('.fav-btn'); if (!btn) return;
    e.preventDefault(); e.stopPropagation();
    const active = btn.dataset.active === '1';
    try {
      await JC.api(active ? 'DELETE' : 'POST', `/api/favorites/${btn.dataset.kind}/${btn.dataset.id}`);
      btn.dataset.active = active ? '0' : '1';
      btn.classList.toggle('btn-warning', !active); btn.classList.toggle('btn-outline-warning', active);
      btn.dispatchEvent(new CustomEvent('fav-changed', { bubbles: true, detail: { active: !active } }));
    } catch (err) { alert(err.message); }
  });

  return { init, favButton };
})();
