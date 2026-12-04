import { icon } from '../../packages/ui/icons.mjs';
import { mountGeometry } from '../../packages/motion/geometry.mjs';
import { createFixtureSource, createResourceReader, deviceOptions, quoteForSelection,
  subscriptionTerms, validSelection } from '../../design/preview/data.mjs';
import { createDemoNotificationPreference, demo, kinds } from '../../design/preview/demo.mjs';
import { formatDate, formatMoney, formatNumber, languageCodes, languages, translate } from '../../design/preview/locale.mjs';
import { createRecords } from '../../design/preview/records.mjs';
import { copy } from './copy.mjs';

const root = document.documentElement;
const main = document.querySelector('main');
const header = document.querySelector('header');
const footer = document.querySelector('footer');
const cabinet = location.pathname === '/cabinet/';
const connect = location.pathname === '/connect/';
const notifications = cabinet ? createDemoNotificationPreference() : null;
const marketingStatus = { unset: 'marketingUnset', opted_in: 'marketingOptedIn', opted_out: 'marketingOptedOut' };
const platforms = new Map([
  ['android', 'Android'], ['ios', 'iOS'], ['windows', 'Windows'], ['macos', 'macOS'], ['linux', 'Linux'],
]);
const themes = ['dark', 'light', 'auto'];
const systemTheme = matchMedia('(prefers-color-scheme: dark)');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const storageKey = 'parallelvpn-web.preferences';
const loading = Object.freeze({ state: 'loading' });
const prefs = { language: 'ru', theme: 'dark', motion: true };
try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (Object.hasOwn(languages, saved?.language)) prefs.language = saved.language;
  if (themes.includes(saved?.theme)) prefs.theme = saved.theme;
  if (typeof saved?.motion === 'boolean') prefs.motion = saved.motion;
} catch { /* The preview also works without local storage. */ }

const t = (key, values) => translate(prefs.language, key, values);
const w = key => copy[prefs.language][key];
const number = value => formatNumber(prefs.language, value);
const date = (value, long) => formatDate(prefs.language, value, long);
const records = createRecords(t, number, date, (amount, currency) => formatMoney(prefs.language, amount, currency));
const tile = name => `<span class="icon-tile">${icon(name)}</span>`;
const artwork = family => `<div class="art" aria-hidden="true"><canvas class="geometry" data-family="${family}"></canvas></div>`;
const image = shape => `<img data-brand="${shape}" src="/packages/branding/${shape}-${root.dataset.theme === 'light' ? 'black' : 'white'}.svg" alt="${shape === 'horizontal' ? 'ParallelVPN' : ''}">`;
const demoLabel = () => `<span class="demo-badge"><i aria-hidden="true"></i>${w('offline')}</span>`;
const slot = name => `<div data-record="${name}" aria-live="polite"></div>`;
const data = new Map();
const source = createFixtureSource();
let selection = { days: subscriptionTerms[0], devices: deviceOptions[0] };
let platform = '';
let scenario = 'default';
let geometry;
const reader = createResourceReader(source, (resource, outcome) => {
  data.set(resource, resource === 'quote' ? quoteForSelection(outcome, selection) : outcome);
  paintRecords();
});

function selectControl(id, name, choices, value, symbol) {
  const label = name ? ` aria-label="${name}"` : '';
  return `<div class="quick-control">${icon(symbol)}<select id="${id}"${label}>
    ${choices.map(([key, text]) => `<option value="${key}" ${key === value ? 'selected' : ''}>${text}</option>`).join('')}
  </select>${icon('chevron')}</div>`;
}

function renderChrome() {
  document.querySelector('.skip').textContent = t('skip');
  header.innerHTML = `<div class="web-shell header-content">
    <a class="wordmark" href="/">${image('horizontal')}</a>
    <nav class="routes" aria-label="${t('nav')}">
      <a href="/" ${!cabinet && !connect ? 'aria-current="page"' : ''}>${w('site')}</a>
      <a href="/cabinet/" ${cabinet ? 'aria-current="page"' : ''}>${w('cabinet')}</a>
      <a href="/connect/" ${connect ? 'aria-current="page"' : ''}>${w('connect')}</a>
    </nav>
    <div class="topbar-actions">
      ${selectControl('language', t('language'), Object.entries(languageCodes), prefs.language, 'globe')}
      ${selectControl('theme', t('theme'), themes.map(theme => [theme, t(theme)]), prefs.theme, 'auto')}
    </div>
  </div>`;
  footer.innerHTML = `<div class="web-shell footer-content">
    <a class="wordmark" href="/">${image('horizontal')}</a>
    <nav aria-label="${w('support')}">
      <a href="/#support">${w('support')}</a><a href="/#privacy">${w('privacy')}</a><a href="/#terms">${w('terms')}</a>
    </nav><span>${t('synthetic')}</span>
  </div>`;
}

function buttons(options, name, chosen, label) {
  return options.map(value => `<label><input type="radio" name="${name}" value="${value}"
    ${value === chosen ? 'checked' : ''}><span>${label(value)}</span></label>`).join('');
}

function renderSite() {
  return `<section class="hero card site-hero">
    ${artwork('flow')}
    <span class="hero-mark" aria-hidden="true">${image('symbol')}</span>
    <div class="hero-copy">
      ${demoLabel()}
      <h1>${w('headline')}</h1>
      <p>${w('lead')}</p>
      <div class="hero-links"><a class="button primary" href="#builder">${w('choose')}</a>
        <a class="button subtle" href="/cabinet/">${w('openCabinet')}</a></div>
    </div>
  </section>
  <section class="web-section" aria-labelledby="platforms">
    <div class="section-heading"><h2 id="platforms">${w('platforms')}</h2><p>${w('compatibility')}</p></div>
    <div class="platform-grid">
      <article class="card section-card"><div class="card-title">${tile('laptop')}
        <h3>${w('desktop')}</h3></div><p>${w('desktopList')}</p></article>
      <article class="card section-card"><div class="card-title">${tile('phone')}
        <h3>${w('mobile')}</h3></div><p>${w('mobileList')}</p></article>
    </div>
  </section>
  <section class="web-section" id="builder" aria-labelledby="builder-title">
    <div class="section-heading"><h2 id="builder-title">${w('choose')}</h2><p>${w('devicesNote')}</p></div>
    <div class="subscription-builder">
      <div class="card section-card builder-options">
        <fieldset><legend>${t('quoteTerm')}</legend><div class="segments">
          ${buttons(subscriptionTerms, 'days', selection.days, value => t('quoteDays', { value: number(value) }))}
        </div></fieldset>
        <fieldset class="builder-devices"><legend>${t('planDeviceSlots')}</legend><div class="segments">
          ${buttons(deviceOptions, 'devices', selection.devices, number)}
        </div></fieldset>
      </div>
      <div class="card section-card builder-quote"><h3>${t('quoteSummary')}</h3>${slot('quote')}</div>
    </div>
  </section>
  ${support()}
  <section class="web-section platform-grid" aria-label="${w('terms')}">
    <article id="privacy" class="card section-card"><h2>${w('privacy')}</h2><p>${w('privacyText')}</p></article>
    <article id="terms" class="card section-card"><h2>${w('terms')}</h2><p>${w('termsText')}</p></article>
  </section>`;
}

function support() {
  return `<section id="support" class="web-section" aria-labelledby="support-title">
    <div class="section-heading"><h2 id="support-title">${w('support')}</h2><p>${w('supportText')}</p></div>
    <div class="card section-card faq-list">
      ${['Plans', 'Access', 'Data', 'Traffic'].map(key => `<details>
        <summary>${w('question' + key)}${icon('chevron')}</summary><p>${w('answer' + key)}</p>
      </details>`).join('')}
    </div>
  </section>`;
}

function renderNotifications() {
  const choices = [['opted_in', 'marketingEnable'], ['opted_out', 'marketingDisable']];
  return `<section class="cabinet-notifications" aria-labelledby="notifications-title">
    <h3 id="notifications-title">${t('notifications')}</h3>
    <div class="settings-row">
      <h4>${t('serviceNotices')}</h4><p>${t('serviceNoticesHint')}</p>
    </div>
    <fieldset class="settings-row" aria-describedby="marketing-hint marketing-demo">
      <legend>${t('marketingNotices')}</legend>
      <p id="marketing-hint">${t('marketingHint')}</p>
      <p id="marketing-demo">${t('marketingDemo')}</p>
      <div class="segments">${choices.map(([value, label]) => `<label>
        <input type="radio" name="marketing-notices" value="${value}" autocomplete="off"
          ${notifications.marketing === value ? 'checked' : ''}><span>${t(label)}</span>
      </label>`).join('')}</div>
      <p id="marketing-status" role="status">${t(marketingStatus[notifications.marketing])}</p>
    </fieldset>
  </section>`;
}

function renderCabinet() {
  return `<section class="hero card cabinet-hero">
    ${artwork('core')}
    <span class="hero-mark" aria-hidden="true">${image('symbol')}</span>
    <div class="hero-copy">
      ${demoLabel()}<h1>${w('cabinet')}</h1><p>${w('accountBody')}</p>
      <p class="account-id">${w('accountNote')} <bdi dir="ltr"><code>${demo.account}</code></bdi></p>
    </div>
  </section>
  <nav class="cabinet-links" aria-label="${t('nav')}">
    <a href="#subscription">${w('subscriptions')}</a><a href="#devices">${t('devices')}</a>
    <a href="#history">${w('history')}</a><a href="#settings">${w('settings')}</a><a href="#support">${w('support')}</a>
  </nav>
  <section class="web-section account-overview" id="subscription" aria-label="${w('subscriptions')}">
    <article class="card section-card" aria-label="${t('subscription')}">${slot('subscription')}</article>
    <article class="card metric">${slot('traffic')}</article>
  </section>
  <section class="web-section card section-card" id="devices" aria-labelledby="devices-title">
    <div class="card-title">${tile('devices')}<h2 id="devices-title">${t('deviceList')}</h2></div><p>${w('readOnly')}</p>${slot('devices')}
  </section>
  <section class="web-section card section-card" id="history" aria-labelledby="history-title">
    <div class="card-title">${tile('calendar')}<h2 id="history-title">${w('history')}</h2></div>${slot('payments')}
  </section>
  <section class="web-section card section-card settings-card" id="settings" aria-labelledby="settings-title">
    <div class="card-title">${tile('profile')}<h2 id="settings-title">${w('settings')}</h2></div>
    <div class="profile-settings">
      ${selectControl('profile-language', t('language'), Object.entries(languages), prefs.language, 'globe')}
      ${selectControl('profile-theme', t('theme'), themes.map(theme => [theme, t(theme)]), prefs.theme, 'auto')}
      <label class="motion-control"><input type="checkbox" id="motion" ${prefs.motion ? 'checked' : ''}> ${t('motion')}</label>
      ${selectControl('fixture', w('source'), ['default', 'zero', 'unknown', 'stale']
        .map(value => [value, t('sample' + value[0].toUpperCase() + value.slice(1))]), scenario, 'activity')}
    </div>
    <p>${w('motionNote')}</p>
    ${renderNotifications()}
  </section>
  ${support()}`;
}

function renderConnect() {
  return `<section class="hero card connect-hero">
    ${artwork('mesh')}
    <span class="hero-mark" aria-hidden="true">${image('symbol')}</span>
    <div class="hero-copy">
      <h1>${w('connect')}</h1><p>${w('connectIntro')}</p>
      <div class="hero-links">
        <a class="button subtle" href="/">${w('backToSite')}</a>
        <a class="button subtle" href="/cabinet/">${w('openCabinet')}</a>
      </div>
    </div>
  </section>
  <div class="web-section platform-grid">
    <section class="card section-card" aria-labelledby="connect-compatibility-title">
      <div class="card-title">${tile('devices')}<h2 id="connect-compatibility-title">${w('connectCompatibility')}</h2></div>
      <div class="connect-selector">
        <label for="connect-platform">${w('connectPlatform')}</label>
        ${selectControl('connect-platform', null, [['', w('connectChoose')], ...platforms], platform, 'laptop')}
      </div>
      <p class="connect-status" aria-live="polite" data-connect-compatibility="unverified">
        <bdi id="connect-platform-name" dir="ltr">${platforms.get(platform) ?? ''}</bdi>
        <span>${w('connectCompatibilityUnverified')}</span>
      </p>
    </section>
    <section class="card section-card" aria-labelledby="connect-access-title">
      <div class="card-title">${tile('activity')}<h2 id="connect-access-title">${w('connectAccess')}</h2></div>
      <p data-connect-access="unknown">${w('connectAccessUnknown')}</p>
    </section>
  </div>`;
}

function paintDevices(node, outcome) {
  node.replaceChildren();
  if (outcome.state !== 'ready') {
    const key = 'data' + outcome.state[0].toUpperCase() + outcome.state.slice(1);
    const caption = document.createElement('p');
    caption.className = 'device-state';
    caption.textContent = t(key, { date: outcome.asOf ? date(outcome.asOf, true) : '' });
    node.append(caption);
  }
  if (!outcome.value?.items.length) return;
  const list = document.createElement('ul');
  list.className = 'item-list';
  for (const device of outcome.value.items) {
    const row = document.createElement('li');
    row.className = 'item-row';
    row.insertAdjacentHTML('beforeend', tile(kinds[device.kind]));
    const text = document.createElement('div');
    text.className = 'item-copy';
    const name = document.createElement('strong');
    name.textContent = records.deviceName(device);
    const registered = document.createElement('span');
    registered.textContent = t('registered', { date: date(device.date, true) });
    text.append(name, registered);
    row.append(text);
    list.append(row);
  }
  node.append(list);
}

function paintRecords() {
  for (const node of main.querySelectorAll('[data-record]')) {
    const { record } = node.dataset;
    const outcome = data.get(record) ?? loading;
    node.setAttribute('aria-busy', String(outcome.state === 'loading'));
    if (record === 'devices') paintDevices(node, outcome);
    else node.innerHTML = {
      quote: () => records.quoteSummary(outcome, selection),
      subscription: () => records.subscriptionDetail(outcome),
      traffic: () => records.trafficDetail(outcome),
      payments: () => records.paymentList(outcome),
    }[record]();
  }
}

function load() {
  data.clear();
  paintRecords();
  return reader.load(cabinet ? ['subscription', 'traffic', 'devices', 'payments'] : ['quote'],
    { selection, scenario });
}

function appearance() {
  const theme = prefs.theme === 'auto' ? (systemTheme.matches ? 'dark' : 'light') : prefs.theme;
  root.dataset.theme = theme;
  root.dataset.motion = !prefs.motion || reducedMotion.matches ? 'off' : document.hidden ? 'paused' : 'on';
  const ink = theme === 'light' ? 'black' : 'white';
  for (const node of document.querySelectorAll('[data-brand]')) {
    node.src = `/packages/branding/${node.dataset.brand}-${ink}.svg`;
  }
  document.querySelector('link[rel="icon"]').href = `/packages/branding/symbol-${ink}.svg`;
  document.querySelector('meta[name="theme-color"]').content = theme === 'dark' ? '#080808' : '#f4f4f4';
  geometry?.update({ mode: root.dataset.motion, theme });
}

function render() {
  geometry?.dispose();
  root.lang = prefs.language;
  root.dir = prefs.language === 'ar' ? 'rtl' : 'ltr';
  document.title = cabinet || connect ? `${w(connect ? 'connect' : 'cabinet')} · ParallelVPN` : 'ParallelVPN';
  renderChrome();
  main.innerHTML = connect ? renderConnect() : cabinet ? renderCabinet() : renderSite();
  main.className = 'web-shell scene';
  main.dataset.entry = 'true';
  const canvas = main.querySelector('canvas');
  geometry = mountGeometry(canvas, { family: canvas.dataset.family, mirror: root.dir === 'rtl', theme: root.dataset.theme });
  appearance();
  paintRecords();
}

document.addEventListener('change', event => {
  const field = event.target;
  if (notifications && field.name === 'marketing-notices') {
    if (field.checked && notifications.choose(field.value)) {
      main.querySelector('#marketing-status').textContent = t(marketingStatus[notifications.marketing]);
    }
    return;
  }
  if (field.id === 'connect-platform') {
    platform = platforms.has(field.value) ? field.value : '';
    document.querySelector('#connect-platform-name').textContent = platforms.get(platform) ?? '';
    return;
  }
  if (field.name === 'days' || field.name === 'devices') {
    const next = { ...selection, [field.name]: Number(field.value) };
    if (validSelection(next)) {
      selection = next;
      load();
    }
    return;
  }
  if (field.id === 'fixture' && ['default', 'zero', 'unknown', 'stale'].includes(field.value)) {
    scenario = field.value;
    load();
    return;
  }
  if (['language', 'profile-language'].includes(field.id) && Object.hasOwn(languages, field.value)) {
    prefs.language = field.value;
  } else if (['theme', 'profile-theme'].includes(field.id) && themes.includes(field.value)) {
    prefs.theme = field.value;
  } else if (field.id === 'motion') {
    prefs.motion = field.checked;
  } else {
    return;
  }
  try { localStorage.setItem(storageKey, JSON.stringify(prefs)); }
  catch { /* The current page still applies the preference. */ }
  if (field.id.endsWith('language')) {
    render();
    document.getElementById(field.id)?.focus({ preventScroll: true });
  } else {
    for (const select of document.querySelectorAll('#theme, #profile-theme')) select.value = prefs.theme;
    appearance();
  }
});
document.addEventListener('click', event => {
  if (!event.target.closest('[data-action="retry"]')) return;
  const node = event.target.closest('[data-record]');
  node.tabIndex = -1;
  node.focus();
  load();
});
for (const media of [systemTheme, reducedMotion]) media.addEventListener('change', appearance);
document.addEventListener('visibilitychange', appearance);
window.addEventListener('pagehide', () => {
  if (document.hidden) geometry?.update({ mode: 'paused' });
});
render();
if (!connect) load();
