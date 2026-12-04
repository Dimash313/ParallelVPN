import { icon } from '../../packages/ui/icons.mjs';
import { mountGeometry } from '../../packages/motion/geometry.mjs';
import { helpTopics, languages, languageCodes, translate, formatDate, formatNumber, formatMoney } from './locale.mjs';
import { createDemoNotificationPreference, demo, kinds } from './demo.mjs';
import {
  createFixtureSource, createResourceReader, deviceOptions, lifecycle, quoteForSelection,
  scenarios, subscriptionTerms, validSelection,
} from './data.mjs';
import { capitalize, createRecords, resourceMessages } from './records.mjs';
import { themes, getPreferences, savePreferences, themeFor, motionState, watchAppearance } from './preferences.mjs';

const tabs = ['home', 'devices', 'bonuses', 'help', 'profile'];
const subpages = { subscription: 'subscriptionDetails', traffic: 'trafficDetails', plans: 'plans', payments: 'payments' };
const resources = { home: ['subscription', 'traffic', 'devices'], devices: ['devices'],
  subscription: ['subscription'], traffic: ['traffic'], plans: ['quote'], payments: ['payments'] };
const widgets = {
  subscription: 'subscription', subscriptionDetail: 'subscription', traffic: 'traffic', trafficDetail: 'traffic',
  addDevice: 'devices', deviceMetric: 'devices', deviceSummary: 'devices', deviceList: 'devices',
  quoteSummary: 'quote', paymentList: 'payments',
};
const root = document.documentElement;
const development = root.dataset.preview === 'development';
const main = document.querySelector('main');
const tabList = document.querySelector('.tabs');
const dialog = document.querySelector('dialog');
const notice = document.querySelector('#notice');
const narrow = matchMedia('(max-width: 760px)');
const prefs = getPreferences();
const notifications = createDemoNotificationPreference();
const marketingStatus = { unset: 'marketingUnset', opted_in: 'marketingOptedIn', opted_out: 'marketingOptedOut' };
const source = createFixtureSource();
const availableData = new Map();
const loading = Object.freeze({ state: 'loading' });
const announcement = document.querySelector('#data-announcement');
let scenario = 'default';
let selection = { days: subscriptionTerms[0], devices: deviceOptions[0] };
let retry = false;
let operation;
const reader = createResourceReader(source, receiveRecord);
let current = readRoute();
let geometry;
let noticeTimer;
let dialogTrigger;

const t = (key, values) => translate(prefs.language, key, values);
const number = value => formatNumber(prefs.language, value);
const date = (value, long) => formatDate(prefs.language, value, long);
const knownCode = value => `<bdi dir="ltr">${value}</bdi>`;
const records = createRecords(t, number, date, (amount, currency) => formatMoney(prefs.language, amount, currency));
const selectedTab = () => Object.hasOwn(subpages, current) ? 'home' : current;
const pageTitle = () => subpages[current] || current;
const widget = name => `<div data-widget="${name}" tabindex="-1"></div>`;
const link = (route, label, style = 'text-link') =>
  `<a class="${style}" href="#${route}" data-route="${route}">${t(label)}</a>`;

function readRoute() {
  const route = location.hash.slice(1);
  return tabs.includes(route) || Object.hasOwn(subpages, route) ? route : 'home';
}

function artwork(family) {
  return `<div class="art" aria-hidden="true"><canvas class="geometry" data-family="${family}"></canvas></div>`;
}

function tile(symbol) {
  return `<span class="icon-tile">${icon(symbol)}</span>`;
}

function overview() {
  return `<section class="hero card" aria-labelledby="plan-name">
    ${artwork('flow')}
    <div class="hero-mark" aria-hidden="true"><img class="brand mark" src="../../packages/branding/symbol-white.svg" alt="" width="33" height="24"></div>
    <div class="hero-copy">
      ${widget('subscription')}
      <div class="hero-actions">${widget('addDevice')}${link('subscription', 'subscriptionDetails', 'button secondary')}</div>
    </div>
  </section>
  <div class="card-grid">
    <section class="card metric" aria-labelledby="traffic-title">
      ${widget('traffic')}${link('traffic', 'trafficDetails')}
    </section>
    <section class="card metric" aria-labelledby="registration-title">
      ${widget('deviceMetric')}${link('devices', 'manageDevices')}
    </section>
  </div>
  <div class="card route-links">${link('plans', 'plans')}${link('payments', 'payments')}</div>`;
}

function devices() {
  return `<section class="card sub-hero" aria-labelledby="registration-title">
    ${artwork('core')}
    <div class="sub-copy">${widget('deviceSummary')}</div>
  </section>
  <section class="card section-card" aria-labelledby="device-list-title" data-widget="deviceList" tabindex="-1"></section>`;
}

function subscription() {
  return `<section class="card sub-hero" aria-labelledby="plan-name">
    ${artwork('flow')}<div class="sub-copy">${widget('subscriptionDetail')}</div>
  </section>
  <div class="card route-links">${link('traffic', 'trafficDetails')}${link('plans', 'plans')}${link('payments', 'payments')}</div>`;
}

function traffic() {
  return `<section class="card metric" aria-labelledby="traffic-title">${widget('trafficDetail')}</section>`;
}

function plans() {
  return `<div class="subscription-builder">
    <section class="card section-card builder-options" aria-label="${t('quoteOptions')}">
      <fieldset>
        <legend>${t('quoteTerm')}</legend>
        <div class="segments" id="quote-terms">${subscriptionTerms.map(days => `<label>
          <input type="radio" name="quote-term" value="${days}" ${selection.days === days ? 'checked' : ''}>
          <span>${t('quoteDays', { value: number(days) })}</span></label>`).join('')}</div>
      </fieldset>
      <fieldset class="builder-devices">
        <legend>${t('planDeviceSlots')}</legend>
        <div class="segments" id="quote-devices">${deviceOptions.map(devices => `<label>
          <input type="radio" name="quote-devices" value="${devices}" ${selection.devices === devices ? 'checked' : ''}>
          <span>${number(devices)}</span></label>`).join('')}</div>
      </fieldset>
    </section>
    <section class="card section-card builder-quote" aria-labelledby="quote-heading">
      <h2 id="quote-heading">${t('quoteSummary')}</h2>
      ${widget('quoteSummary')}
    </section>
  </div>`;
}

function payments() {
  return `<div class="card section-card">${widget('paymentList')}</div>`;
}

function bonuses() {
  const referralLink = demo.referralUrl.replace(/(\/(?!\/)|\?|_)/g, '$1<wbr>');
  return `<section class="card sub-hero" aria-labelledby="referral-title">
    ${artwork('particles')}
    <div class="sub-copy"><div class="card-title">${tile('bonuses')}<h2 id="referral-title">${t('referralTitle')}</h2></div>
      <p>${t('referralDescription')}</p>
      <div class="referral">
        <div class="code-block"><span>${t('referralLink')}</span><code id="referral-link" dir="ltr" tabindex="0">${referralLink}</code></div>
        <div class="referral-actions">
          <button type="button" class="button primary" data-action="copy">${icon('copy')}${t('copyLink')}</button>
          <button type="button" class="button secondary" data-action="share">${icon('share')}${t('shareLink')}</button>
        </div>
      </div>
    </div>
  </section>
  <section class="card section-card settings-card" aria-labelledby="promo-title">
    <div class="card-title">${tile('spark')}<h2 id="promo-title">${t('promoTitle')}</h2></div>
    <p id="promo-hint">${t('promoDescription', { code: knownCode(demo.promo) })}</p>
    <form id="promo-form" class="promo-form">
      <label for="promo">${t('promoLabel')}</label>
      <div class="field-row"><input id="promo" name="promo" dir="ltr" maxlength="16" autocomplete="off" autocapitalize="characters"
        spellcheck="false" aria-describedby="promo-hint promo-result" required><button class="button primary">${t('apply')}</button></div>
      <p id="promo-result" class="form-result" role="status"></p>
    </form>
  </section>`;
}

function help() {
  const questions = helpTopics.map(topic =>
    `<details><summary><span>${t('faq' + topic)}</span>${icon('chevron')}</summary><p>${t('answer' + topic)}</p></details>`).join('');
  return `<section class="card sub-hero help-hero" aria-labelledby="faq-title">
    ${artwork('mesh')}
    <div class="sub-copy"><div class="card-title">${tile('help')}<h2 id="faq-title">${t('faq')}</h2></div></div>
  </section>
  <section class="card faq-list miniapp-faq" aria-labelledby="faq-title">${questions}</section>`;
}

function themeRadios() {
  const icons = { dark: 'moon', light: 'sun', auto: 'auto' };
  return `<fieldset class="settings-row"><legend>${t('theme')}</legend><p id="theme-hint">${t('themeHint')}</p>
    <div class="segments">${themes.map(theme => `<label><input type="radio" name="theme" id="theme-${theme}" value="${theme}" aria-describedby="theme-hint"
      ${prefs.theme === theme ? 'checked' : ''}><span>${icon(icons[theme])}${t(theme)}</span></label>`).join('')}</div>
    </fieldset>`;
}

function notificationSettings() {
  const choices = [['opted_in', 'marketingEnable'], ['opted_out', 'marketingDisable']];
  return `<section class="card section-card notification-settings" aria-labelledby="notifications-title">
    <h2 id="notifications-title">${t('notifications')}</h2>
    <div class="settings-row">
      <h3>${t('serviceNotices')}</h3><p>${t('serviceNoticesHint')}</p>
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

function profile() {
  return `<section class="card account-card" aria-labelledby="account-title">
    <span class="account-logo" aria-hidden="true"><img class="brand mark" src="../../packages/branding/symbol-white.svg" alt="" width="36" height="26"></span>
    <div><h2 id="account-title">${t('account')}</h2><p>${t('accountId')} <code dir="ltr">${demo.account}</code></p></div>
  </section>
  <section class="card section-card settings-card" aria-labelledby="preferences-title">
    <h2 id="preferences-title">${t('preferences')}</h2>
    <div class="settings-row"><label for="profile-language">${t('language')}</label><p id="language-hint">${t('languageHint')}</p>
      <div class="field-select"><select id="profile-language" data-pref="language" aria-describedby="language-hint">${languageOptions()}</select>${icon('chevron')}</div>
    </div>
    ${themeRadios()}
    <div class="settings-row switch-row"><div><label for="motion-switch">${t('motion')}</label><p id="motion-hint">${t('motionHint')}</p></div>
      <span class="switch"><input id="motion-switch" data-pref="motion" type="checkbox" role="switch" aria-describedby="motion-hint" ${prefs.motion ? 'checked' : ''}><span></span></span>
    </div>
  </section>
  ${notificationSettings()}
  ${development ? `<section class="card section-card demo-switch" aria-labelledby="demo-scenario-title">
    <h2 id="demo-scenario-title"><label for="demo-scenario">${t('demoScenario')}</label></h2>
    <p id="scenario-hint">${t('sampleScenarioHint')}</p>
    <div class="field-select"><select id="demo-scenario" aria-describedby="scenario-hint">
      ${scenarios.map(value => `<option value="${value}" ${value === scenario ? 'selected' : ''}>
        ${t((lifecycle.includes(value) ? 'status' : 'sample') + capitalize(value))}</option>`).join('')}
    </select>${icon('chevron')}</div>
  </section>` : ''}`;
}

const screens = { home: overview, devices, bonuses, help, profile, subscription, traffic, plans, payments };

function paintRecords(resource) {
  for (const node of main.querySelectorAll('[data-widget]')) {
    const name = node.dataset.widget;
    const key = widgets[name];
    if (resource && key !== resource) continue;
    const result = availableData.get(key) ?? loading;
    node.setAttribute('aria-busy', String(result.state === 'loading'));
    node.innerHTML = name === 'quoteSummary' ? records.quoteSummary(result, selection) : records[name](result);
  }
}

function receiveRecord(resource, incoming) {
  const result = resource === 'quote' ? quoteForSelection(incoming, selection) : incoming;
  availableData.set(resource, result);
  paintRecords(resource);
  const keys = resources[current] ?? [];
  if (keys.some(key => availableData.get(key)?.state === 'loading')) return;
  announcement.textContent = keys.map(key => {
    const outcome = availableData.get(key);
    const message = t('data' + capitalize(outcome.state), {
      date: outcome.asOf ? date(outcome.asOf, true) : '',
    });
    return t('dataUpdate', { resource: t(resourceMessages[key]), message });
  }).join(' ');
}

function loadRecords() {
  reader.cancel();
  availableData.clear();
  const keys = resources[current] ?? [];
  announcement.textContent = keys.length ? t('dataLoading') : '';
  for (const key of keys) availableData.set(key, loading);
  paintRecords();
  if (keys.length) reader.load(keys, { scenario, retry, selection });
}

function cancelOperation() {
  operation?.abort();
  operation = undefined;
}


function languageOptions(short = false) {
  return Object.entries(languages).map(([lang, name]) =>
    `<option value="${lang}" lang="${lang}" ${lang === prefs.language ? 'selected' : ''}>${short ? languageCodes[lang] : name}</option>`).join('');
}

function paintLocale(restoreFocus) {
  root.lang = prefs.language;
  root.dir = prefs.language === 'ar' ? 'rtl' : 'ltr';
  document.querySelectorAll('[data-copy]').forEach(node => { node.textContent = t(node.dataset.copy); });
  document.querySelector('.quick-language').innerHTML = `<div class="quick-control language-control">${icon('globe')}
    <select id="top-language" data-pref="language" aria-label="${t('language')}">${languageOptions(true)}</select>${icon('chevron')}</div>`;
  document.querySelector('.quick-theme').innerHTML = `<div class="quick-control theme-control"><span id="theme-icon"></span>
    <select id="top-theme" data-pref="theme" aria-label="${t('theme')}">${themes.map(theme =>
      `<option value="${theme}" ${prefs.theme === theme ? 'selected' : ''}>${t(theme)}</option>`).join('')}</select>${icon('chevron')}</div>`;
  tabList.setAttribute('aria-label', t('nav'));
  tabList.innerHTML = tabs.map(tab => `<button type="button" class="tab" role="tab" id="tab-${tab}" data-tab="${tab}"
    aria-controls="panel-${tab}">${icon(tab)}<span>${t(tab)}</span></button>`).join('');
  paintPanel();
  updateAppearance();
  if (restoreFocus) document.getElementById(restoreFocus)?.focus({ preventScroll: true });
}

function paintPanel(enter = false) {
  main.dataset.screen = current;
  tabList.querySelectorAll('[role="tab"]').forEach(tab => {
    const active = tab.dataset.tab === selectedTab();
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
  });
  main.innerHTML = tabs.map(tab => {
    const active = tab === selectedTab();
    return `<section id="panel-${tab}" role="tabpanel" aria-labelledby="tab-${tab}" ${active ? '' : 'hidden'}>
      ${active ? `<div class="scene" data-entry="${enter}">
        <div class="page-heading">
          ${Object.hasOwn(subpages, current) ? `<span class="route-back">${link('home', 'backOverview')}</span>` : ''}
          <h1 tabindex="-1">${t(pageTitle())}</h1><p>${t(pageTitle() + 'Description')}</p></div>
        ${screens[current]()}
      </div>` : ''}
    </section>`;
  }).join('');
  document.title = `${t(pageTitle())} · ParallelVPN`;
  paintRecords();
  updateBrand();
  drawArt();
}

function drawArt() {
  geometry?.dispose();
  const canvas = main.querySelector('.geometry');
  geometry = canvas && mountGeometry(canvas, {
    family: canvas.dataset.family, mirror: root.dir === 'rtl', theme: root.dataset.theme,
  });
  geometry?.update({ mode: root.dataset.motion, theme: root.dataset.theme });
}

function updateBrand() {
  const ink = root.dataset.theme === 'light' ? 'black' : 'white';
  document.querySelectorAll('img.brand').forEach(image => {
    const shape = image.classList.contains('mark') ? 'symbol' : 'horizontal';
    const src = `../../packages/branding/${shape}-${ink}.svg`;
    if (image.getAttribute('src') !== src) image.src = src;
  });
  const favicon = document.querySelector('link[rel="icon"]');
  const src = `../../packages/branding/symbol-${ink}.svg`;
  if (favicon.getAttribute('href') !== src) favicon.href = src;
}

function updateAppearance() {
  const resolved = themeFor(prefs.theme);
  root.dataset.motion = motionState(prefs.motion);
  root.dataset.theme = resolved;
  geometry?.update({ mode: root.dataset.motion, theme: resolved });
  updateBrand();
  document.querySelector('meta[name="theme-color"]').content = resolved === 'dark' ? '#080808' : '#f4f4f4';
  const themeIcon = document.querySelector('#theme-icon');
  const symbol = { dark: 'moon', light: 'sun', auto: 'auto' }[prefs.theme];
  if (themeIcon.dataset.icon !== symbol) {
    themeIcon.dataset.icon = symbol;
    themeIcon.innerHTML = icon(symbol);
  }
  document.querySelector('#top-theme').value = prefs.theme;
  const radio = document.querySelector('#theme-' + prefs.theme);
  if (radio) radio.checked = true;
}

function go(tab, { focusHeading = false, historyEntry = true } = {}) {
  if (tab === current) return;
  reader.cancel();
  cancelOperation();
  if (dialog.open) dialog.close();
  notice.replaceChildren();
  availableData.clear();
  current = tab;
  if (historyEntry) history.pushState(null, '', '#' + tab);
  paintPanel(true);
  loadRecords();
  window.scrollTo(0, 0);
  if (focusHeading) main.querySelector('h1').focus({ preventScroll: true });
}

function selectTabWithKeys(event) {
  if (!event.target.matches('[role="tab"]')) return;
  const keys = narrow.matches ? ['ArrowLeft', 'ArrowRight'] : ['ArrowUp', 'ArrowDown'];
  let index = tabs.indexOf(event.target.dataset.tab);
  if (event.key === 'Home') index = 0;
  else if (event.key === 'End') index = tabs.length - 1;
  else if (keys.includes(event.key)) {
    const direction = narrow.matches && root.dir === 'rtl' ? -1 : 1;
    index = (index + direction * (event.key === keys[1] ? 1 : -1) + tabs.length) % tabs.length;
  } else return;
  event.preventDefault();
  tabList.querySelectorAll('[role="tab"]').forEach(tab => { tab.tabIndex = -1; });
  const next = document.getElementById('tab-' + tabs[index]);
  next.tabIndex = 0;
  next.focus();
}

function showNotice(message, { success = true } = {}) {
  clearTimeout(noticeTimer);
  const pulse = success ? '<span class="pulse-light" aria-hidden="true"></span>' : '';
  notice.innerHTML = `${pulse}${icon(success ? 'check' : 'copy')}<span>${message}</span>`;
  noticeTimer = setTimeout(() => notice.replaceChildren(), 3800);
}

async function copyReferral(link, feedback) {
  try {
    await navigator.clipboard.writeText(demo.referralUrl);
  } catch {
    if (!link.isConnected) return;
    link.focus();
    const selection = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(link);
    selection.removeAllRanges();
    selection.addRange(range);
    showNotice(t('copyFailed'), { success: false });
    return;
  }
  if (link.isConnected) showNotice(t(feedback));
}

async function shareReferral(link) {
  const data = { title: t('referralTitle'), text: t('referralDescription'), url: demo.referralUrl };
  try {
    if (typeof navigator.share === 'function' && (!navigator.canShare || navigator.canShare(data))) {
      await navigator.share(data);
      return;
    }
  } catch (error) {
    if (error?.name === 'AbortError') return;
  }
  if (link.isConnected) await copyReferral(link, 'shareCopied');
}

function editableDevices() {
  const devices = availableData.get('devices');
  if (devices?.state === 'ready' || devices?.state === 'empty') return devices.value;
}

function openDeviceDialog(trigger) {
  const removal = trigger.dataset.action === 'remove';
  const devices = editableDevices();
  if (!devices) return;
  const device = devices.items.find(item => String(item.id) === trigger.dataset.device);
  if (removal ? !device : !devices.available) return;
  dialogTrigger = trigger;
  dialog.setAttribute('aria-labelledby', 'dialog-title');
  dialog.innerHTML = `<form id="device-form" data-removal="${device?.id || ''}">
    <div class="dialog-heading"><h2 id="dialog-title">${removal ? t('removeDevice', { name: records.deviceName(device) }) : t('addDevice')}</h2>
      <button class="button icon-button" type="button" data-action="close" aria-label="${t('close')}">${icon('close')}</button></div>
    ${removal ? `<p>${t('confirmRemove')}</p>` : `<label for="kind">${t('deviceKinds')}</label>
      <div class="field-select"><select id="kind" name="kind" autofocus>${Object.keys(kinds).map(kind =>
        `<option value="${kind}">${t(kind)}</option>`).join('')}</select>${icon('chevron')}</div>`}
    <p role="status"></p>
    <div class="dialog-actions"><button type="button" class="button secondary" data-action="close" ${removal ? 'autofocus' : ''}>${t('cancel')}</button>
      <button class="button primary">${removal ? t('remove') : t('addDevice')}</button></div>
  </form>`;
  dialog.showModal();
}

document.addEventListener('click', async event => {
  if (event.target.closest('.skip')) {
    event.preventDefault();
    main.focus();
    return;
  }
  const tab = event.target.closest('[data-tab]');
  if (tab) {
    go(tab.dataset.tab);
    tab.tabIndex = 0;
    return;
  }
  const route = event.target.closest('[data-route]');
  if (route && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
    event.preventDefault();
    go(route.dataset.route, { focusHeading: true });
    return;
  }
  const trigger = event.target.closest('[data-action]');
  if (!trigger) return;
  const action = trigger.dataset.action;
  if (action === 'add' || action === 'remove') openDeviceDialog(trigger);
  if (action === 'close') {
    cancelOperation();
    dialog.close();
  }
  if (action === 'retry') {
    trigger.closest('[data-widget]').focus({ preventScroll: true });
    retry = true;
    loadRecords();
  }
  if (action === 'copy' || action === 'share') {
    const link = main.querySelector('#referral-link');
    if (!link) return;
    if (action === 'share') await shareReferral(link);
    else await copyReferral(link, 'copied');
  }
});

async function mutate(form, action, payload, complete) {
  if (operation) return;
  const request = operation = new AbortController();
  const button = form.querySelector('button:not([type="button"])');
  button.disabled = true;
  form.setAttribute('aria-busy', 'true');
  try {
    const result = await source.mutate(action, payload, { scenario, signal: request.signal });
    if (operation === request && form.isConnected) complete(result);
  } catch {
    if (operation === request && form.isConnected) showNotice(t('writeFailed'), { success: false });
  } finally {
    if (operation === request) operation = undefined;
    form.removeAttribute('aria-busy');
    button.disabled = false;
  }
}

document.addEventListener('submit', event => {
  const form = event.target;
  if (form.id === 'promo-form') {
    event.preventDefault();
    const input = form.elements.promo;
    mutate(form, 'promo', input.value, result => {
      const message = t(result, { code: knownCode(demo.promo), value: number(demo.bonus) });
      form.querySelector('#promo-result').innerHTML = message;
      input.setAttribute('aria-invalid', String(result === 'promoInvalid'));
      if (result === 'promoSuccess') showNotice(message);
    });
  }
  if (form.id === 'device-form') {
    event.preventDefault();
    if (!dialog.open || form !== dialog.querySelector('form')) return;
    const devices = editableDevices();
    const addition = form.dataset.removal === '';
    const id = Number(form.dataset.removal);
    const kind = form.elements.kind?.value;
    const allowed = devices && (addition
      ? devices.available > 0 && Object.hasOwn(kinds, kind)
      : devices.items.some(device => device.id === id));
    if (!allowed) {
      form.querySelector('[role="status"]').textContent = t('writeFailed');
      return;
    }
    mutate(form, addition ? 'add' : 'remove', addition ? kind : id, changed => {
      if (changed !== true) {
        dialog.querySelector('[role="status"]').textContent = t('writeFailed');
        return;
      }
      dialogTrigger = undefined;
      dialog.close();
      const summary = main.querySelector('[data-widget="deviceSummary"]') ?? main.querySelector('h1');
      loadRecords();
      summary?.focus({ preventScroll: true });
      showNotice(t(addition ? 'added' : 'removed'));
    });
  }
});

document.addEventListener('input', event => {
  if (event.target.id === 'promo') event.target.removeAttribute('aria-invalid');
});

document.addEventListener('change', event => {
  const control = event.target;
  if (current === 'profile' && control.name === 'marketing-notices') {
    if (control.checked && notifications.choose(control.value)) {
      main.querySelector('#marketing-status').textContent = t(marketingStatus[notifications.marketing]);
    }
    return;
  }
  if (current === 'plans' && (control.name === 'quote-term' || control.name === 'quote-devices')) {
    const next = control.name === 'quote-term'
      ? { ...selection, days: Number(control.value) } : { ...selection, devices: Number(control.value) };
    if (validSelection(next)) {
      selection = next;
      loadRecords();
    }
    return;
  }
  if (development && control.id === 'demo-scenario' && scenarios.includes(control.value)) {
    scenario = control.value;
    retry = false;
    cancelOperation();
    loadRecords();
    return;
  }
  const preference = control.dataset.pref || (control.name === 'theme' ? 'theme' : '');
  if (!preference) return;
  prefs[preference] = preference === 'motion' ? control.checked : control.value;
  savePreferences(prefs);
  if (preference === 'language') {
    cancelOperation();
    if (dialog.open) dialog.close();
    notice.replaceChildren();
    paintLocale(control.id);
  } else updateAppearance();
});

dialog.addEventListener('cancel', cancelOperation);
dialog.addEventListener('close', () => {
  if (dialogTrigger?.isConnected) dialogTrigger.focus();
});
tabList.addEventListener('keydown', selectTabWithKeys);
tabList.addEventListener('focusout', event => {
  if (!tabList.contains(event.relatedTarget)) tabList.querySelectorAll('[role="tab"]').forEach(tab => {
    tab.tabIndex = tab.dataset.tab === selectedTab() ? 0 : -1;
  });
});
const orient = () => tabList.setAttribute('aria-orientation', narrow.matches ? 'horizontal' : 'vertical');
narrow.addEventListener('change', orient);
window.addEventListener('hashchange', () => go(readRoute(), {
  historyEntry: false, focusHeading: main.contains(document.activeElement),
}));

root.dataset.theme = themeFor(prefs.theme);
paintLocale();
loadRecords();
orient();
watchAppearance(updateAppearance);
