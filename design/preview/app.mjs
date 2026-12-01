import { icon } from '../../packages/ui/icons.mjs';
import { mountGeometry } from '../../packages/motion/geometry.mjs';
import { languages, languageCodes, translate, formatDate, formatNumber } from './locale.mjs';
import { demo, kinds, createDemoSession } from './demo.mjs';
import { themes, getPreferences, savePreferences, themeFor, motionState, watchAppearance } from './preferences.mjs';

const tabs = ['home', 'devices', 'bonuses', 'help', 'profile'];
const root = document.documentElement;
const main = document.querySelector('main');
const tabList = document.querySelector('.tabs');
const dialog = document.querySelector('dialog');
const notice = document.querySelector('#notice');
const narrow = matchMedia('(max-width: 760px)');
const prefs = getPreferences();
const session = createDemoSession();
let current = readRoute();
let geometry;
let noticeTimer;
let dialogTrigger;

const t = (key, values) => translate(prefs.language, key, values);
const number = value => formatNumber(prefs.language, value);
const date = (value, long) => formatDate(prefs.language, value, long);
const knownCode = value => `<bdi dir="ltr">${value}</bdi>`;

function readRoute() {
  const route = location.hash.slice(1);
  return tabs.includes(route) ? route : 'home';
}

function addButton() {
  return `<button class="button primary" type="button" data-action="add" ${session.available ? '' : 'disabled'}>${icon('plus')}${t('addDevice')}</button>`;
}

function artwork(family) {
  return `<div class="art" aria-hidden="true"><canvas class="geometry" data-family="${family}"></canvas></div>`;
}

function tile(symbol) {
  return `<span class="icon-tile">${icon(symbol)}</span>`;
}

function deviceName(device) {
  return `${t(device.kind)} ${number(device.id)}`;
}

function overview() {
  const percent = demo.used / session.allowance * 100;
  return `<section class="hero card" aria-labelledby="plan-name">
    ${artwork('flow')}
    <div class="hero-mark" aria-hidden="true"><img class="brand mark" src="../../packages/branding/symbol-white.svg" alt="" width="33" height="24"></div>
    <div class="hero-copy">
      <div class="entitlement">${icon('check')}${t('subscription')}</div>
      <h2 id="plan-name"><bdi dir="ltr">${t('plan')}</bdi></h2>
      <p class="term">${icon('calendar')} ${t('validUntil')} <time datetime="${demo.until}">${date(demo.until, true)}</time></p>
      ${addButton()}
      ${session.available ? '' : `<p class="capacity-note">${t('capacity')}</p>`}
    </div>
  </section>
  <div class="card-grid">
    <section class="card metric" aria-labelledby="traffic-title">
      <div class="card-title">${tile('activity')}<h2 id="traffic-title">${t('traffic')}</h2></div>
      <p class="metric-value"><strong>${number(demo.used)}</strong> <span>${t('usedOf', { total: number(session.allowance) })}</span></p>
      <div class="usage-bar" role="meter" aria-labelledby="traffic-title" aria-valuemin="0" aria-valuemax="${session.allowance}"
        aria-valuenow="${demo.used}" aria-valuetext="${t('leftData', { value: number(session.allowance - demo.used) })}">
        <span style="--fill:${percent}%"></span>
      </div>
      <div class="metric-foot"><span>${t('leftData', { value: number(session.allowance - demo.used) })}</span><span>${t('usageSnapshot', { date: date(demo.snapshot) })}</span></div>
    </section>
    <section class="card metric" aria-labelledby="registration-title">
      <div class="card-title">${tile('devices')}<h2 id="registration-title">${t('registration')}</h2></div>
      <p class="metric-value"><strong>${number(session.devices.length)}</strong> <span>${t('deviceLimit', { total: number(demo.capacity) })}</span></p>
      <div class="slots" aria-hidden="true">${Array.from({ length: demo.capacity }, (_, i) =>
        `<span${i < session.devices.length ? ' class="filled"' : ''}></span>`).join('')}</div>
      <div class="metric-foot"><span>${t('slotsAvailable', { count: number(session.available) })}</span>
        <a class="text-link" href="#devices" data-route="devices">${t('manageDevices')}</a>
      </div>
    </section>
  </div>`;
}

function devices() {
  const rows = session.devices.map(device => `<li class="item-row">
    ${tile(kinds[device.kind])}
    <div class="item-copy"><strong>${deviceName(device)}</strong><span>${t('registered', { date: date(device.date, true) })}</span></div>
    <button type="button" class="button subtle" data-action="remove" data-device="${device.id}"
      aria-label="${t('removeDevice', { name: deviceName(device) })}">${t('remove')}</button>
  </li>`).join('');
  return `<section class="card sub-hero" aria-labelledby="device-count">
    ${artwork('core')}
    <div class="sub-copy"><h2 id="device-count">${t('registration')}</h2>
      <p class="metric-value"><strong>${number(session.devices.length)}</strong> <span>${t('deviceLimit', { total: number(demo.capacity) })}</span></p>
      ${addButton()}${session.available ? '' : `<p class="capacity-note">${t('capacity')}</p>`}
    </div>
  </section>
  <section class="card section-card" aria-labelledby="device-list-title">
    <h2 id="device-list-title">${t('deviceList')}</h2>
    ${rows ? `<ul class="item-list">${rows}</ul>` : `<div class="empty">${tile('devices')}<div><strong>${t('noDevices')}</strong><p>${t('noDevicesDescription')}</p></div></div>`}
  </section>`;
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
  const questions = ['Sub', 'Device', 'Traffic', 'Network'].map(item =>
    `<details><summary>${t('faq' + item)}${icon('chevron')}</summary><p>${t('answer' + item)}</p></details>`).join('');
  return `<section class="card sub-hero help-hero" aria-labelledby="faq-title">
    ${artwork('mesh')}
    <div class="sub-copy"><div class="card-title">${tile('help')}<h2 id="faq-title">${t('faq')}</h2></div></div>
  </section>
  <section class="card faq-list" aria-labelledby="faq-title">${questions}</section>`;
}

function themeRadios() {
  const icons = { dark: 'moon', light: 'sun', auto: 'auto' };
  return `<fieldset class="settings-row"><legend>${t('theme')}</legend><p id="theme-hint">${t('themeHint')}</p>
    <div class="segments">${themes.map(theme => `<label><input type="radio" name="theme" id="theme-${theme}" value="${theme}" aria-describedby="theme-hint"
      ${prefs.theme === theme ? 'checked' : ''}><span>${icon(icons[theme])}${t(theme)}</span></label>`).join('')}</div>
    </fieldset>`;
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
  </section>`;
}

const screens = { home: overview, devices, bonuses, help, profile };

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
  tabList.querySelectorAll('[role="tab"]').forEach(tab => {
    const active = tab.dataset.tab === current;
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
  });
  main.innerHTML = tabs.map(tab => {
    const active = tab === current;
    return `<section id="panel-${tab}" role="tabpanel" aria-labelledby="tab-${tab}" ${active ? '' : 'hidden'}>
      ${active ? `<div class="scene" data-entry="${enter}">
        <div class="page-heading"><h1 tabindex="-1">${t(tab)}</h1><p>${t(tab + 'Description')}</p></div>
        ${screens[tab]()}
      </div>` : ''}
    </section>`;
  }).join('');
  document.title = `${t(current)} · ParallelVPN`;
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
  current = tab;
  if (historyEntry) history.pushState(null, '', '#' + tab);
  paintPanel(true);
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

function openDeviceDialog(trigger) {
  const removal = trigger.dataset.action === 'remove';
  const device = session.devices.find(item => item.id === Number(trigger.dataset.device));
  if (removal ? !device : !session.available) return;
  dialogTrigger = trigger;
  dialog.setAttribute('aria-labelledby', 'dialog-title');
  dialog.innerHTML = `<form id="device-form" data-removal="${device?.id || ''}">
    <div class="dialog-heading"><h2 id="dialog-title">${removal ? t('removeDevice', { name: deviceName(device) }) : t('addDevice')}</h2>
      <button class="button icon-button" type="button" data-action="close" aria-label="${t('close')}">${icon('close')}</button></div>
    ${removal ? `<p>${t('confirmRemove')}</p>` : `<label for="kind">${t('deviceKinds')}</label>
      <div class="field-select"><select id="kind" name="kind" autofocus>${Object.keys(kinds).map(kind =>
        `<option value="${kind}">${t(kind)}</option>`).join('')}</select>${icon('chevron')}</div>`}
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
  if (action === 'close') dialog.close();
  if (action === 'copy' || action === 'share') {
    const link = main.querySelector('#referral-link');
    if (!link) return;
    if (action === 'share') await shareReferral(link);
    else await copyReferral(link, 'copied');
  }
});

document.addEventListener('submit', event => {
  const form = event.target;
  if (form.id === 'promo-form') {
    event.preventDefault();
    const input = form.elements.promo;
    const result = session.apply(input.value);
    const message = t(result, { code: knownCode(demo.promo), value: number(demo.bonus) });
    form.querySelector('#promo-result').innerHTML = message;
    input.setAttribute('aria-invalid', String(result === 'promoInvalid'));
    if (result === 'promoSuccess') showNotice(message);
  }
  if (form.id === 'device-form') {
    event.preventDefault();
    const id = Number(form.dataset.removal);
    const changed = id ? session.remove(id) : session.add(form.elements.kind.value);
    dialog.close();
    if (!changed) return;
    paintPanel();
    const focusTarget = main.querySelector(id ? '[data-action="remove"]' : '[data-action="add"]:enabled');
    (focusTarget || main.querySelector('h1')).focus({ preventScroll: true });
    showNotice(t(id ? 'removed' : 'added'));
  }
});

document.addEventListener('input', event => {
  if (event.target.id === 'promo') event.target.removeAttribute('aria-invalid');
});

document.addEventListener('change', event => {
  const control = event.target;
  const preference = control.dataset.pref || (control.name === 'theme' ? 'theme' : '');
  if (!preference) return;
  prefs[preference] = preference === 'motion' ? control.checked : control.value;
  savePreferences(prefs);
  if (preference === 'language') {
    notice.replaceChildren();
    paintLocale(control.id);
  } else updateAppearance();
});

dialog.addEventListener('close', () => {
  if (dialogTrigger?.isConnected) dialogTrigger.focus();
});
tabList.addEventListener('keydown', selectTabWithKeys);
tabList.addEventListener('focusout', event => {
  if (!tabList.contains(event.relatedTarget)) tabList.querySelectorAll('[role="tab"]').forEach(tab => {
    tab.tabIndex = tab.dataset.tab === current ? 0 : -1;
  });
});
const orient = () => tabList.setAttribute('aria-orientation', narrow.matches ? 'horizontal' : 'vertical');
narrow.addEventListener('change', orient);
window.addEventListener('hashchange', () => go(readRoute(), { historyEntry: false }));

root.dataset.theme = themeFor(prefs.theme);
paintLocale();
orient();
watchAppearance(updateAppearance);
