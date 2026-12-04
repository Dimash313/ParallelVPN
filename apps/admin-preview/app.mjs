import { icon } from '../../packages/ui/icons.mjs';
import { mountGeometry } from '../../packages/motion/geometry.mjs';
import { createFixtureSource, createResourceReader, validSelection } from '../../design/preview/data.mjs';
import { createRecords } from '../../design/preview/records.mjs';
import { formatDate, formatMoney, formatNumber, languageCodes, languages, translate } from '../../design/preview/locale.mjs';
import { label } from './copy.mjs';
import { allowed, catalogFor, newCampaign, newHealthPreview, newSession, rolePages, saveCampaign, saveCatalog,
  scenarios } from './model.mjs';
import { deviceList, escape, symbols, viewAccounts, viewAudit, viewCatalog, viewHealth, viewHealthObservation,
  viewOverview, viewPayments, viewPromotions, viewSupport } from './views.mjs';

const root = document.documentElement;
const main = document.querySelector('main');
const announcement = document.querySelector('.announcement');
const pages = {
  overview: viewOverview, accounts: viewAccounts, catalog: viewCatalog, promotions: viewPromotions,
  payments: viewPayments, support: viewSupport, audit: viewAudit, health: viewHealth,
};
const roles = ['admin', 'support', 'billing', 'reviewer'];
const themes = ['dark', 'light', 'auto'];
const systemTheme = matchMedia('(prefers-color-scheme: dark)');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const prefs = { language: 'ru', theme: 'dark' };
const prefsKey = 'parallelvpn-admin.appearance';
try {
  const saved = JSON.parse(localStorage.getItem(prefsKey));
  if (Object.hasOwn(languages, saved?.language)) prefs.language = saved.language;
  if (themes.includes(saved?.theme)) prefs.theme = saved.theme;
} catch { /* Appearance can still be changed for this page. */ }

let role = 'admin';
let page = pageForHash();
let session = newSession();
let draft = { ...session.campaigns[0] };
let selection = { days: 30, devices: 1 };
let scenario = 'default';
const health = newHealthPreview();
let geometry;
const data = new Map();
const loading = Object.freeze({ state: 'loading' });
const l = key => label(prefs.language, key);
const t = (key, values) => translate(prefs.language, key, values);
const number = value => formatNumber(prefs.language, value);
const date = (value, long) => formatDate(prefs.language, value, long);
const records = createRecords(t, number, date, (amount, currency) => formatMoney(prefs.language, amount, currency));
const reader = createResourceReader(createFixtureSource(), (name, result) => {
  data.set(name, result);
  paintRecords(name);
});

function pageForHash() {
  const hash = location.hash.slice(1);
  return Object.hasOwn(pages, hash) ? hash : 'overview';
}

function quick(id, name, values, selected, symbol) {
  return `<div class="quick-control">${icon(symbol)}<select id="${id}" aria-label="${name}">
    ${values.map(([key, text]) => `<option value="${key}" ${key === selected ? 'selected' : ''}>${text}</option>`).join('')}
  </select>${icon('chevron')}</div>`;
}

function brand(shape, className = '') {
  const ink = root.dataset.theme === 'light' ? 'black' : 'white';
  return `<img class="${className}" data-brand="${shape}" src="/packages/branding/${shape}-${ink}.svg"
    alt="${shape === 'horizontal' ? 'ParallelVPN' : ''}">`;
}

function shell() {
  document.querySelector('.skip').textContent = t('skip');
  document.querySelector('.rail-brand').innerHTML = brand('horizontal') + `<p>${l('panel')}</p>`;
  const nav = document.querySelector('.admin-nav');
  nav.setAttribute('aria-label', t('nav'));
  nav.innerHTML = rolePages[role].map(section => `<a class="tab" href="#${section}"
    ${section === page ? 'aria-current="page"' : ''}>${icon(symbols[section])}<span>${l(section)}</span></a>`).join('');
  document.querySelector('.rail-bottom').innerHTML = `<span class="rail-symbol">${brand('symbol')}</span>
    <div><strong>${l('session')}</strong><span>${t('synthetic')}</span></div>`;
  document.querySelector('header').innerHTML = `<div class="topbar-title">${brand('horizontal', 'mobile-brand')}
    <span class="topbar-desktop">${l('panel')}</span></div>
    <div class="topbar-actions">
      ${quick('role', l('role'), roles.map(key => [key, l(key === 'support' ? 'supportRole' : key)]), role, 'profile')}
      ${quick('language', t('language'), Object.entries(languageCodes), prefs.language, 'globe')}
      ${quick('theme', t('theme'), themes.map(key => [key, t(key)]), prefs.theme, 'auto')}
    </div>`;
  document.querySelector('footer').innerHTML = `<span>${t('synthetic')}</span>
    <button class="button subtle" type="button" id="reset">${l('reset')}</button>`;
}

function appearance() {
  const theme = prefs.theme === 'auto' ? (systemTheme.matches ? 'dark' : 'light') : prefs.theme;
  root.dataset.theme = theme;
  root.dataset.motion = reducedMotion.matches ? 'off' : document.hidden ? 'paused' : 'on';
  geometry?.update({ mode: root.dataset.motion, theme });
  const ink = theme === 'dark' ? 'white' : 'black';
  for (const image of document.querySelectorAll('[data-brand]')) image.src = `/packages/branding/${image.dataset.brand}-${ink}.svg`;
  document.querySelector('link[rel="icon"]').href = `/packages/branding/symbol-${ink}.svg`;
  document.querySelector('meta[name="theme-color"]').content = theme === 'dark' ? '#080808' : '#f4f4f4';
}

function showPage({ load = false, focus = '' } = {}) {
  geometry?.dispose();
  geometry = null;
  const visible = allowed(role, page);
  const heading = page === 'overview' ? '' : `<header class="page-heading"><h1 tabindex="-1">${l(page)}</h1>
    <p>${l(visible ? page + 'Hint' : 'restricted')}</p></header>`;
  main.innerHTML = `<div class="scene" data-entry="true">${heading}
    ${visible ? pages[page]({ l, t, number, date, role, session, draft, selection,
      scenario, health, language: prefs.language, placeholders: catalogFor(session, selection) }) : ''}</div>`;
  if (page === 'overview') main.querySelector('h1').tabIndex = -1;
  const canvas = main.querySelector('canvas');
  if (canvas) geometry = mountGeometry(canvas, { family: canvas.dataset.family,
    mirror: root.dir === 'rtl', theme: root.dataset.theme });
  appearance();
  document.title = `${l(page)} · ParallelVPN`;
  if (load) loadRecords();
  else paintRecords();
  if (page === 'promotions' && visible) paintNotice();
  if (focus) main.querySelector(focus)?.focus({ preventScroll: true });
}

function paintRecords(only) {
  for (const node of main.querySelectorAll('[data-resource]')) {
    const name = node.dataset.resource;
    if (only && only !== name) continue;
    const result = data.get(name) ?? loading;
    node.setAttribute('aria-busy', String(result.state === 'loading'));
    node.innerHTML = {
      subscription: () => records.subscriptionDetail(result),
      traffic: () => records.trafficDetail(result),
      devices: () => deviceList(result, t, number, date),
      payments: () => records.paymentList(result),
    }[name]();
  }
}

function loadRecords() {
  reader.cancel();
  data.clear();
  paintRecords();
  const resources = [...main.querySelectorAll('[data-resource]')].map(node => node.dataset.resource);
  if (resources.length) reader.load(resources, { scenario: page === 'accounts' ? scenario : 'default' });
}

function paintNotice() {
  const update = (key, value) => { main.querySelector(`[data-preview="${key}"]`).textContent = value; };
  update('channel', l(draft.channel));
  update('audience', l(draft.audience));
  update('subject', draft.subject.trim() || l('notificationDefault'));
  update('message', draft.message.trim() || l('notificationBody'));
  const percent = new Intl.NumberFormat(prefs.language, { style: 'percent' });
  update('discount', Number.isInteger(draft.discount) && draft.discount >= 1 && draft.discount <= 100
    ? percent.format(draft.discount / 100) : '—');
}

function pullDraft(form) {
  const fields = new FormData(form);
  for (const key of ['name', 'scope', 'scopeValue', 'state', 'start', 'end', 'channel',
    'audience', 'subject', 'message']) draft[key] = fields.get(key) ?? '';
  draft.discount = fields.get('discount') === '' ? NaN : Number(fields.get('discount'));
}

function setCampaign(id, focus) {
  const selected = session.campaigns.find(campaign => campaign.id === id);
  draft = selected ? { ...selected } : newCampaign();
  showPage({ focus });
}

document.addEventListener('input', event => {
  if (!allowed(role, 'promotions') || event.target.form?.id !== 'campaign-form') return;
  pullDraft(event.target.form);
  paintNotice();
});

document.addEventListener('change', event => {
  const field = event.target;
  if (field.id === 'role' && roles.includes(field.value)) {
    role = field.value;
    page = 'overview';
    history.replaceState(null, '', '#overview');
    shell();
    showPage({ load: true });
    document.querySelector('#role').focus({ preventScroll: true });
  } else if ((field.id === 'language' && Object.hasOwn(languages, field.value))
      || (field.id === 'theme' && themes.includes(field.value))) {
    prefs[field.id] = field.value;
    try { localStorage.setItem(prefsKey, JSON.stringify(prefs)); }
    catch { /* Appearance also works without storage. */ }
    root.lang = prefs.language;
    root.dir = prefs.language === 'ar' ? 'rtl' : 'ltr';
    if (field.id === 'language') {
      shell();
      showPage();
      document.querySelector('#language').focus({ preventScroll: true });
    } else appearance();
  } else if (page === 'accounts' && field.name === 'scenario' && scenarios.includes(field.value)) {
    scenario = field.value;
    loadRecords();
  } else if (page === 'health' && allowed(role, page)
      && field === main.querySelector('[name="healthScenario"]')) {
    if (!health.select(field.value)) {
      field.value = health.scenario;
      return;
    }
    main.querySelector('#health-observation').innerHTML = viewHealthObservation({
      l, language: prefs.language, observation: health.observation,
    });
  } else if (page === 'promotions' && allowed(role, page)) {
    if (field.name === 'campaign') setCampaign(field.value, '[name="campaign"]');
    else if (field.name === 'scope') {
      pullDraft(field.form);
      draft.scopeValue = { global: '', term: '30', slots: '1', category: 'newAccounts', code: '' }[draft.scope];
      showPage({ focus: '[name="scope"]' });
    }
  } else if (page === 'catalog' && allowed(role, page) && ['days', 'devices'].includes(field.name)) {
    const next = { ...selection, [field.name]: Number(field.value) };
    if (validSelection(next)) {
      selection = next;
      const controls = field.form.elements;
      const stored = catalogFor(session, selection);
      controls.price.value = stored.price;
      controls.allowance.value = stored.allowance;
    }
  }
});

document.addEventListener('submit', event => {
  event.preventDefault();
  if (page === 'promotions' && event.target.id === 'campaign-form' && allowed(role, page)) {
    pullDraft(event.target);
    const result = saveCampaign(session, role, draft);
    if (result.errors) {
      main.querySelector('.form-errors').innerHTML = `<ul>${result.errors.map(key => `<li>${escape(l(key))}</li>`).join('')}</ul>`;
      return;
    }
    draft = { ...result.campaign };
    showPage({ focus: '#campaign-form button[type="submit"]' });
    announcement.textContent = l('saved');
  } else if (page === 'catalog' && event.target.id === 'catalog-form') {
    const fields = new FormData(event.target);
    const saved = saveCatalog(session, role, selection, {
      price: fields.get('price'), allowance: fields.get('allowance'),
    });
    announcement.textContent = l(saved ? 'catalogSaved' : 'restricted');
  }
});

document.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.id === 'reset') {
    session = newSession();
    draft = { ...session.campaigns[0] };
    selection = { days: 30, devices: 1 };
    scenario = 'default';
    health.reset();
    showPage({ load: true });
    announcement.textContent = l('resetDone');
  } else if (button.dataset.action === 'new' && allowed(role, 'promotions') && page === 'promotions') {
    setCampaign('new', '[name="name"]');
  } else if (button.dataset.action === 'retry') loadRecords();
});

window.addEventListener('hashchange', () => {
  if (location.hash === '#main') return;
  page = pageForHash();
  shell();
  showPage({ load: true, focus: 'h1' });
  window.scrollTo(0, 0);
});
document.addEventListener('visibilitychange', appearance);
for (const media of [systemTheme, reducedMotion]) media.addEventListener('change', appearance);
root.lang = prefs.language;
root.dir = prefs.language === 'ar' ? 'rtl' : 'ltr';
shell();
showPage({ load: true });
