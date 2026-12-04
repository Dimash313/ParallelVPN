import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';
import { helpTopics, languages, translate, formatMoney, formatNumber } from './locale.mjs';
import { demo } from './demo.mjs';
import { artifactDirectory, createAxeEvidence, launchPinnedBrowser, report, verifyCiHead } from './browser-tools.mjs';
import { measureArtContrast } from './contrast-check.mjs';
import { previewUrl, startPreview } from './serve.mjs';

const commit = verifyCiHead();
const require = createRequire(import.meta.url);
const axeSource = require.resolve('axe-core/axe.min.js');
const browser = await launchPinnedBrowser();
const axe = createAxeEvidence({
  surface: 'mini-app', commit, browser: browser.version(), directory: artifactDirectory,
  tags: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'],
});
const server = await startPreview({ port: 0, development: true });
const base = previewUrl(server);
assert.equal(server.address().address, '127.0.0.1');
const tabs = ['home', 'devices', 'bonuses', 'help', 'profile'];
const details = { subscription: 'subscriptionDetails', traffic: 'trafficDetails', plans: 'plans', payments: 'payments' };
const allScreens = [...tabs, ...Object.keys(details)];
const wide = { width: 1440, height: 900 };
const phone = { width: 390, height: 844 };
const issues = [];
const appOrigin = new URL(base).origin;
const msg = (lang, key) => translate(lang, key);

async function pageAt(options, init, url = base) {
  const context = await browser.newContext(options);
  const page = await context.newPage();
  if (init) await page.addInitScript(init);
  await page.addInitScript(() => {
    const clear = CanvasRenderingContext2D.prototype.clearRect;
    window.canvasDraws = new Map();
    CanvasRenderingContext2D.prototype.clearRect = function (...args) {
      window.canvasDraws.set(this.canvas, (window.canvasDraws.get(this.canvas) || 0) + 1);
      return clear.apply(this, args);
    };
    if (window.Worker) {
      window.geometryWorkers = new Set();
      window.Worker = class extends Worker {
        constructor(...args) {
          super(...args);
          window.geometryWorkers.add(this);
        }

        terminate() {
          window.geometryWorkers.delete(this);
          super.terminate();
        }
      };
    }
    const probe = new OffscreenCanvas(32, 32).getContext('2d', { willReadFrequently: true });
    window.geometryPixels = () => {
      const canvas = document.querySelector('.geometry');
      if (!canvas) return '';
      probe.clearRect(0, 0, 32, 32);
      probe.drawImage(canvas, 0, 0, 32, 32);
      const pixels = probe.getImageData(0, 0, 32, 32).data;
      let signature = 0;
      for (let i = 3; i < pixels.length; i += 4) signature = (Math.imul(signature, 31) + pixels[i]) | 0;
      return String(signature);
    };
  });
  page.on('pageerror', error => issues.push(error.message));
  page.on('console', event => { if (event.type() === 'error') issues.push(event.text()); });
  page.on('request', request => {
    if (new URL(request.url()).origin !== appOrigin) issues.push('Unexpected request: ' + request.url());
    if (['fetch', 'xhr'].includes(request.resourceType())) issues.push('Unexpected data request: ' + request.url());
  });
  const res = await page.goto(url, { waitUntil: 'load' });
  assert.equal(res.status(), 200);
  await page.getByRole('heading', { level: 1 }).waitFor();
  await waitForRecords(page);
  return page;
}

const waitForRecords = page => page.waitForFunction(() => !document.querySelector('main [aria-busy="true"]'));

async function activate(page, tab) {
  if (tabs.includes(tab)) await page.locator('#tab-' + tab).click();
  else await page.evaluate(route => { location.hash = route; }, tab);
  await page.locator(`main[data-screen="${tab}"] h1`).waitFor();
  await waitForRecords(page);
}

async function checkDataScenarios(page) {
  const state = (key, result) => page.locator(`[data-widget="${key}"] [data-state="${result}"]`);
  async function choose(scenario, tab = 'home') {
    await activate(page, 'profile');
    await page.locator('#demo-scenario').selectOption(scenario);
    await activate(page, tab);
  }

  await page.locator('a[data-route="subscription"]').click();
  assert.equal(await page.locator(':focus').getAttribute('tabindex'), '-1');
  assert.equal(await page.locator(':focus').evaluate(node => node.tagName), 'H1');
  await waitForRecords(page);
  assert.equal(await page.locator('[data-lifecycle]').getAttribute('data-lifecycle'), 'active');
  await screenshot(page, 'dark-subscription-en');
  await page.goBack();
  await page.locator('main[data-screen="home"]').waitFor();
  const leftDuringLoad = await page.evaluate(() => {
    document.querySelector('#tab-profile').click();
    document.querySelector('#tab-home').click();
    const busy = document.querySelector('main [aria-busy="true"]');
    document.querySelector('#tab-profile').click();
    return Boolean(busy);
  });
  assert.equal(leftDuringLoad, true);
  await page.waitForTimeout(220);
  assert.equal(await page.locator('main').getAttribute('data-screen'), 'profile');
  assert.equal(await page.locator('#data-announcement').textContent(), '');

  await choose('zero', 'traffic');
  assert.equal(await page.getByRole('meter').getAttribute('aria-valuenow'), '0');
  await choose('unknown');
  assert.equal(await page.getByRole('meter').count(), 0);
  await state('traffic', 'unknown').waitFor();
  await state('subscription', 'unknown').waitFor();
  await state('deviceMetric', 'unknown').waitFor();
  await screenshot(page, 'dark-unknown-en');

  await choose('stale');
  await state('traffic', 'stale').waitFor();
  await state('subscription', 'stale').waitFor();
  await state('deviceMetric', 'stale').waitFor();
  assert.equal(await page.getByRole('meter').getAttribute('aria-valuenow'), '24');
  await activate(page, 'devices');
  assert.equal(await page.locator('.item-row').count(), 2);
  assert.equal(await page.locator('[data-action="remove"], [data-action="add"]').count(), 0);
  await choose('unavailable');
  await state('traffic', 'unavailable').waitFor();
  assert.equal(await page.getByRole('meter').count(), 0);
  await choose('retry');
  const retry = state('traffic', 'error').getByRole('button');
  await retry.waitFor();
  const wasLoading = await retry.evaluate(button => {
    button.click();
    return document.querySelector('[data-widget="traffic"]').getAttribute('aria-busy');
  });
  assert.equal(wasLoading, 'true');
  await waitForRecords(page);
  assert.equal(await page.locator(':focus').getAttribute('data-widget'), 'traffic');
  assert.equal(await page.getByRole('meter').getAttribute('aria-valuenow'), '36.8');
  assert.match(await page.locator('#data-announcement').textContent(), /Demo data loaded/);

  await choose('empty', 'devices');
  assert.equal(await page.locator('.empty strong').textContent(), msg('en', 'noDevices'));
  await activate(page, 'payments');
  await state('paymentList', 'empty').waitFor();
  await activate(page, 'plans');
  assert.equal(await page.locator('[data-quote-price]').textContent(), msg('en', 'quoteUnconfigured'));

  for (const status of ['pending', 'expired', 'exhausted', 'suspended', 'revoked']) {
    await choose(status, 'subscription');
    assert.equal(await page.locator('[data-lifecycle]').getAttribute('data-lifecycle'), status);
  }
  await choose('default', 'plans');
  const termValues = page.locator('#quote-terms input');
  const devices = page.locator('#quote-devices input');
  const selectedDevice = page.locator('#quote-devices input:checked');
  const price = page.locator('[data-quote-price]');
  const traffic = page.locator('[data-quote-traffic]');
  const termState = page.locator('[data-quote-term]');
  const deviceState = page.locator('[data-quote-devices]');
  const summary = page.locator('[data-quote-state]');
  assert.deepEqual(await termValues.evaluateAll(nodes => nodes.map(node => node.value)), ['30', '90', '180', '360']);
  assert.equal(await selectedDevice.inputValue(), '1');
  assert.equal(await price.textContent(), msg('en', 'quoteUnconfigured'));
  assert.equal(await traffic.textContent(), msg('en', 'quoteUnconfigured'));
  assert.equal(await page.locator('.subscription-builder button, .subscription-builder a').count(), 0);
  await screenshot(page, 'dark-subscription-builder-en');

  await termValues.first().focus();
  await page.keyboard.press('Tab');
  assert.equal(await selectedDevice.evaluate(input => input.matches(':focus-visible')), true);
  assert.equal(await selectedDevice.evaluate(input => getComputedStyle(input.nextElementSibling).outlineStyle), 'solid');
  await page.keyboard.press('ArrowRight');
  assert.equal(await selectedDevice.inputValue(), '2');
  assert.equal(await selectedDevice.evaluate(input => input === document.activeElement), true);
  assert.equal(await deviceState.textContent(), '2');
  await page.keyboard.press('ArrowLeft');
  assert.equal(await selectedDevice.inputValue(), '1');

  await choose('quoteSample', 'plans');
  assert.equal(await price.textContent(), formatMoney('en', 12.34, 'USD'));
  const loadingPair = await page.locator('#quote-terms input[value="90"]').evaluate(input => {
    input.click();
    document.querySelector('#quote-devices input[value="3"]').click();
    return {
      state: document.querySelector('[data-quote-state]').dataset.quoteState,
      price: document.querySelector('[data-quote-price]').textContent,
    };
  });
  assert.deepEqual(loadingPair, { state: 'loading', price: '—' });
  await waitForRecords(page);
  assert.equal(await termState.textContent(), '90 days');
  assert.equal(await deviceState.textContent(), '3');
  assert.equal(await traffic.textContent(), '123 GB');
  assert.equal(await price.textContent(), formatMoney('en', 56.78, 'USD'));
  await page.locator('[data-quote-sample]').waitFor();
  await screenshot(page, 'dark-subscription-quote-sample-en');

  const changedDevices = await devices.nth(3).evaluate(input => {
    input.click();
    return ['devices', 'price', 'traffic'].map(field => document.querySelector(`[data-quote-${field}]`).textContent);
  });
  assert.deepEqual(changedDevices, ['4', '—', '—']);
  await waitForRecords(page);
  assert.equal(await termState.textContent(), '90 days');
  assert.equal(await price.textContent(), msg('en', 'quoteUnconfigured'));

  await page.locator('#quote-terms input[value="180"]').check();
  await page.locator('#quote-terms input[value="360"]').check();
  await devices.last().check();
  await waitForRecords(page);
  assert.equal(await termState.textContent(), '360 days');
  assert.equal(await deviceState.textContent(), '10');
  assert.equal(await price.textContent(), msg('en', 'quoteUnconfigured'));
  assert.equal(await page.locator('[data-quote-sample]').count(), 0);

  await choose('stale', 'plans');
  assert.equal(await summary.getAttribute('data-quote-state'), 'staleQuote');
  assert.equal(await price.textContent(), '—');
  assert.equal(await traffic.textContent(), '—');
  await state('quoteSummary', 'staleQuote').getByRole('button').click();
  await waitForRecords(page);
  assert.equal(await price.textContent(), msg('en', 'quoteUnconfigured'));
  await choose('retry', 'plans');
  await state('quoteSummary', 'error').getByRole('button').click();
  await waitForRecords(page);
  assert.equal(await deviceState.textContent(), '10');
  assert.equal(await price.textContent(), msg('en', 'quoteUnconfigured'));
  await activate(page, 'devices');
  assert.equal(await page.locator('.item-row').count(), 2);
  assert.match(await page.locator('[data-widget="deviceSummary"] .metric-value').textContent(), /5 slots/);

  await choose('default', 'plans');
  await page.locator('#top-theme').selectOption('light');
  await page.locator('#top-language').selectOption('ar');
  await page.setViewportSize({ ...phone, height: 920 });
  await waitForRecords(page);
  assert.equal(await selectedDevice.inputValue(), '10');
  await page.getByRole('radio', { name: formatNumber('ar', 9), exact: true }).check();
  assert.equal(await deviceState.textContent(), formatNumber('ar', 9));
  await page.getByRole('radio', { name: formatNumber('ar', 10), exact: true }).check();
  await waitForRecords(page);
  assert.equal(await deviceState.textContent(), formatNumber('ar', 10));
  await screenshot(page, 'light-subscription-builder-ar');
  await page.setViewportSize(phone);
  await activate(page, 'payments');
  assert.equal(await page.locator('html').getAttribute('dir'), 'rtl');
  assert.equal(await page.locator('.payment-list li').count(), 3);
  assert.equal(await page.locator('.payment-list code[dir="ltr"]').count(), 3);
  await screenshot(page, 'light-payments-ar');

  await activate(page, 'profile');
  await page.locator('#demo-scenario').selectOption('empty');
  await page.reload();
  assert.equal(await page.locator('#demo-scenario').inputValue(), 'default');
}

async function assertDeviceLayout(page, language, scaleText, label) {
  const group = page.getByRole('group', { name: msg(language, 'planDeviceSlots'), exact: true });
  const radios = group.getByRole('radio');
  const values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
  assert.deepEqual(await radios.evaluateAll(inputs => inputs.map(input => Number(input.value))), values, label);
  assert.deepEqual(await radios.evaluateAll(inputs => inputs.map(input => input.labels[0].textContent.trim())),
    values.map(value => formatNumber(language, value)), label);
  assert.equal(await group.getByRole('radio', { checked: true }).count(), 1, label);

  const buttons = await group.locator('.segments span').evaluateAll(spans => spans.map(span => {
    const { x, y, width, height } = span.getBoundingClientRect();
    return { x, y, width, height, color: getComputedStyle(span).backgroundColor };
  }));
  assert.notEqual(buttons[0].color, buttons[1].color, label);
  const rows = new Map();
  for (const { x, y, width, height } of buttons) {
    assert.ok(width >= 44 && height >= 44, label);
    const row = rows.get(y) ?? [];
    if (row.length) assert.ok(language === 'ar' ? x < row.at(-1) : x > row.at(-1), label);
    row.push(x);
    rows.set(y, row);
  }
  if (scaleText) assert.ok(rows.size > 2, label);
  else assert.deepEqual([...rows.values()].map(row => row.length), [5, 5], label);
}

async function noOverflow(page, label) {
  const sizes = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth,
    clippedHeroCopy: Array.from(document.querySelectorAll('.hero-copy, .sub-copy'))
      .some(node => node.scrollWidth > node.clientWidth + 1),
  }));
  assert.ok(sizes.content <= sizes.viewport + 1, `${label}: ${JSON.stringify(sizes)}`);
  assert.equal(sizes.clippedHeroCopy, false, label);
  assert.equal(await page.getByRole('tab').count(), 5);
  assert.equal(await page.getByRole('tabpanel').count(), 1);
}

async function checkHelpKeyboard(page) {
  await activate(page, 'help');
  const entries = page.locator('.miniapp-faq > details');
  const stored = () => page.evaluate(() => ({
    local: Object.entries(localStorage), session: Object.entries(sessionStorage), cookies: document.cookie,
  }));
  const context = page.context();
  for (const language of Object.keys(languages)) {
    await page.locator('#top-language').selectOption(language);
    await page.waitForFunction(() => [...document.images].every(image => image.complete));
    assert.equal(await entries.count(), helpTopics.length);
    assert.equal(await page.locator('main .page-heading p').textContent(), msg(language, 'helpDescription'));
    assert.equal(await page.locator('main :is(a, form, input, button, textarea, [data-widget], [data-action])').count(), 0);
    assert.equal(await page.locator('#data-announcement').textContent(), '');
    const before = await stored();
    const cookies = await context.cookies();
    const url = page.url();
    const requests = [];
    const recordRequest = request => requests.push(request.url());
    context.on('request', recordRequest);
    try {
      await page.locator('#top-theme').focus();
      for (const [index, topic] of helpTopics.entries()) {
        const entry = entries.nth(index);
        const question = entry.locator('summary');
        const answer = entry.locator('p');
        const checkFocus = async () => {
          assert.ok(await question.evaluate(node => node === document.activeElement), `${language}/${topic}`);
        };
        assert.equal(await question.textContent(), msg(language, 'faq' + topic));
        assert.equal(await answer.isVisible(), false);
        await page.keyboard.press('Tab');
        await checkFocus();
        assert.equal(await question.evaluate(node => getComputedStyle(node).outlineStyle), 'solid');
        await page.keyboard.press(index % 2 ? 'Space' : 'Enter');
        await checkFocus();
        assert.ok(await answer.isVisible());
        assert.equal(await answer.textContent(), msg(language, 'answer' + topic));
        await page.keyboard.press(index % 2 ? 'Enter' : 'Space');
        await checkFocus();
        assert.equal(await answer.isVisible(), false);
      }
      assert.equal(await page.locator('.miniapp-faq details[open]').count(), 0);
      assert.deepEqual(await stored(), before);
      assert.deepEqual(await context.cookies(), cookies);
      assert.deepEqual(requests, []);
      assert.equal(page.url(), url);
      assert.equal(await page.locator('#data-announcement').textContent(), '');
    } finally {
      context.off('request', recordRequest);
    }
  }
  await entries.last().locator('summary').click();
  assert.equal(await page.locator('.miniapp-faq details[open]').count(), 1);
  await activate(page, 'home');
  assert.equal(await page.locator('.miniapp-faq').count(), 0);
  await page.goBack();
  await page.locator('main[data-screen="help"]').waitFor();
  assert.equal(await entries.count(), helpTopics.length);
  assert.equal(await page.locator('.miniapp-faq details[open]').count(), 0);
}

async function inspectExpandedHelp(page, language, label) {
  const entries = page.locator('.miniapp-faq > details');
  assert.equal(await page.locator('#faq-title').textContent(), msg(language, 'faq'), label);
  assert.equal(await page.locator('main .page-heading p').textContent(), msg(language, 'helpDescription'), label);
  assert.equal(await page.locator('html').getAttribute('dir'), language === 'ar' ? 'rtl' : 'ltr', label);
  assert.equal(await page.locator('html').getAttribute('data-motion'), 'off', label);
  assert.equal(await entries.count(), helpTopics.length, label);
  await entries.evaluateAll(items => items.forEach(item => { item.open = true; }));
  for (const [index, topic] of helpTopics.entries()) {
    const entry = entries.nth(index);
    const summary = entry.locator('summary');
    const answer = entry.locator('p');
    assert.equal(await summary.textContent(), msg(language, 'faq' + topic), label);
    assert.equal(await answer.textContent(), msg(language, 'answer' + topic), label);
    assert.ok(await answer.isVisible(), label);
    assert.ok(await entry.evaluate(node =>
      [...node.querySelectorAll('summary, summary > span, p')].every(part =>
        part.scrollWidth <= part.clientWidth + 1)
      && node.querySelector('summary').getBoundingClientRect().height >= 44), label);
  }
  await noOverflow(page, label);
}

async function screenshot(page, name) {
  if (!process.env.CAPTURE) return;
  await mkdir(artifactDirectory, { recursive: true });
  await page.mouse.move(0, 0);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(420);
  await page.screenshot({ path: resolve(artifactDirectory, name + '.png'), scale: 'css', animations: 'disabled' });
}

const signature = page => page.evaluate(() => window.geometryPixels());

async function assertStatic(page) {
  await page.waitForFunction(() => !['', '0'].includes(window.geometryPixels()));
  // Let a frame already being committed by the worker reach the canvas.
  await page.waitForTimeout(100);
  const initial = await signature(page);
  await page.waitForTimeout(230);
  assert.equal(await signature(page), initial);
}

async function assertAnimated(page) {
  await page.waitForFunction(() => !['', '0'].includes(window.geometryPixels()));
  const initial = await signature(page);
  await page.waitForFunction(previous => window.geometryPixels() !== previous, initial);
}

async function assertReferralLayout(page, lang, label) {
  const link = page.locator('#referral-link');
  assert.equal(await link.textContent(), demo.referralUrl, label);
  assert.equal(await link.getAttribute('dir'), 'ltr', label);
  assert.equal(await page.getByRole('link').filter({ hasText: demo.referralUrl }).count(), 0);
  assert.equal(await page.getByRole('button', { name: msg(lang, 'copyLink') }).count(), 1);
  assert.equal(await page.getByRole('button', { name: msg(lang, 'shareLink') }).count(), 1);
  assert.equal(await page.getByRole('textbox', { name: msg(lang, 'promoLabel') }).count(), 1);
  assert.ok(await link.evaluate(node => node.scrollWidth <= node.clientWidth + 1), label);
}

async function assertNotificationLayout(page, language, label, status = 'marketingUnset') {
  const section = page.getByRole('region', { name: msg(language, 'notifications'), exact: true });
  assert.ok(await section.getByRole('heading', { name: msg(language, 'serviceNotices'), exact: true }).isVisible(), label);
  assert.ok(await section.getByText(msg(language, 'serviceNoticesHint'), { exact: true }).isVisible(), label);
  const marketing = section.getByRole('group', { name: msg(language, 'marketingNotices'), exact: true });
  assert.equal(await marketing.getByRole('radio').count(), 2, label);
  assert.ok(await marketing.getByText(msg(language, 'marketingHint'), { exact: true }).isVisible(), label);
  assert.ok(await marketing.getByText(msg(language, 'marketingDemo'), { exact: true }).isVisible(), label);
  const choices = [['marketingEnable', 'marketingOptedIn'], ['marketingDisable', 'marketingOptedOut']];
  for (const [key, checkedStatus] of choices) {
    const choice = marketing.getByRole('radio', { name: msg(language, key), exact: true });
    assert.equal(await choice.isChecked(), status === checkedStatus, label);
    assert.ok(await choice.evaluate(input => {
      const text = input.nextElementSibling;
      return input.getBoundingClientRect().height >= 44 && text.scrollWidth <= text.clientWidth + 1;
    }), label);
  }
  assert.equal(await section.getByRole('status').textContent(), msg(language, status), label);
  assert.equal(await page.locator('html').getAttribute('dir'), language === 'ar' ? 'rtl' : 'ltr', label);
}

async function checkNotificationChoices(page) {
  await activate(page, 'profile');
  await assertNotificationLayout(page, 'en', 'initial notification settings');
  await page.locator('.notification-settings').scrollIntoViewIfNeeded();
  await screenshot(page, 'notifications-en-dark-unset');

  const context = page.context();
  const stored = () => page.evaluate(() => ({
    local: Object.entries(localStorage), session: Object.entries(sessionStorage), cookies: document.cookie,
  }));
  const before = await stored();
  const cookies = await context.cookies();
  const requests = [];
  const recordRequest = request => requests.push(request.url());
  context.on('request', recordRequest);
  try {
    await page.locator('#motion-switch').focus();
    await page.keyboard.press('Tab');
    assert.equal(await page.locator(':focus').getAttribute('value'), 'opted_in');
    assert.equal(await page.locator(':focus').evaluate(input => getComputedStyle(input.nextElementSibling).outlineStyle), 'solid');
    await page.keyboard.press('Space');
    await assertNotificationLayout(page, 'en', 'keyboard opt in', 'marketingOptedIn');
    await page.keyboard.press('ArrowDown');
    assert.equal(await page.locator(':focus').getAttribute('value'), 'opted_out');
    await assertNotificationLayout(page, 'en', 'keyboard opt out', 'marketingOptedOut');
    assert.deepEqual(await stored(), before);
    assert.deepEqual(await context.cookies(), cookies);
    assert.deepEqual(requests, []);
  } finally {
    context.off('request', recordRequest);
  }

  await activate(page, 'bonuses');
  await assertReferralLayout(page, 'en', 'bonuses after opt out');
  await activate(page, 'plans');
  assert.equal(await page.locator('[data-quote-price]').textContent(), msg('en', 'quoteUnconfigured'));
  await activate(page, 'profile');
  await assertNotificationLayout(page, 'en', 'return to profile', 'marketingOptedOut');
  await page.locator('#profile-language').selectOption('ar');
  assert.equal(await page.locator(':focus').getAttribute('id'), 'profile-language');
  await page.locator('#theme-auto').check();
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.locator('html[data-theme="dark"][data-motion="off"]').waitFor();
  await assertNotificationLayout(page, 'ar', 'localized auto dark', 'marketingOptedOut');
  await page.emulateMedia({ colorScheme: 'light' });
  await page.locator('html[data-theme="light"][data-motion="off"]').waitFor();
  await page.setViewportSize(phone);
  await assertNotificationLayout(page, 'ar', 'localized auto light', 'marketingOptedOut');
  await page.locator('.notification-settings').evaluate(section => section.scrollIntoView({ block: 'start' }));
  assert.ok(await page.locator('#marketing-status').evaluate(status =>
    status.getBoundingClientRect().bottom <= document.querySelector('.rail').getBoundingClientRect().top));
  await screenshot(page, 'notifications-ar-light-opted-out');

  const saved = await stored();
  assert.deepEqual(saved.local.map(([key, value]) => [key, JSON.parse(value)]), [
    ['parallelvpn-preview.preferences', { theme: 'auto', language: 'ar', motion: true }],
  ]);
  assert.deepEqual(saved.session, before.session);
  assert.deepEqual(saved.cookies, before.cookies);
  await page.reload();
  await page.locator('#notifications-title').waitFor();
  await assertNotificationLayout(page, 'ar', 'reload resets choice');
  assert.equal(await page.locator('#top-theme').inputValue(), 'auto');
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'light');
  assert.deepEqual(await stored(), saved);
}

async function assertShareFallbacks(page) {
  await activate(page, 'bonuses');
  const share = page.getByRole('button', { name: msg('ar', 'shareLink') });
  const copy = page.getByRole('button', { name: msg('ar', 'copyLink') });
  await page.evaluate(() => {
    const test = window.shareTest = { mode: 'native', shares: [], copies: [] };
    Object.defineProperties(navigator, {
      canShare: { configurable: true, value: () => test.mode !== 'unsupported' },
      share: {
        configurable: true, get: () => test.mode === 'missing' ? undefined : async data => {
          test.shares.push(data);
          if (test.mode === 'abort') throw new DOMException('', 'AbortError');
          if (test.mode === 'reject') throw new DOMException('', 'NotAllowedError');
        },
      },
      clipboard: {
        configurable: true, value: { writeText: async text => {
          if (test.mode === 'manual') throw new DOMException('', 'NotAllowedError');
          test.copies.push(text);
        } },
      },
    });
  });
  const changeMode = mode => page.evaluate(value => { window.shareTest.mode = value; }, mode);
  await share.click();
  assert.deepEqual(await page.evaluate(() => window.shareTest.shares), [{
    title: msg('ar', 'referralTitle'), text: msg('ar', 'referralDescription'), url: demo.referralUrl,
  }]);
  await changeMode('abort');
  await share.click();
  assert.equal(await page.locator('#notice').textContent(), '');
  assert.deepEqual(await page.evaluate(() => window.shareTest.copies), []);

  for (const mode of ['missing', 'unsupported', 'reject']) {
    await changeMode(mode);
    await share.click();
    assert.equal(await page.locator('#notice').textContent(), msg('ar', 'shareCopied'));
  }
  const result = await page.evaluate(() => window.shareTest);
  assert.deepEqual(result.copies, Array(3).fill(demo.referralUrl));
  assert.equal(result.shares.length, 3); // native, cancellation and rejection

  await changeMode('manual');
  await copy.click();
  assert.equal(await page.locator(':focus').getAttribute('id'), 'referral-link');
  assert.equal(await page.evaluate(() => getSelection().toString()), demo.referralUrl);
  assert.equal(await page.locator('#notice').textContent(), msg('ar', 'copyFailed'));
  assert.equal(await page.locator('#notice .pulse-light').count(), 0);
  await page.evaluate(() => {
    Object.defineProperty(navigator, 'share', { value: undefined });
    Object.defineProperty(navigator, 'clipboard', { value: undefined });
  });
  await share.click();
  assert.equal(await page.evaluate(() => getSelection().toString()), demo.referralUrl);
  assert.equal(await page.locator('#promo').inputValue(), '');
}

async function contrast(page) {
  const palette = await page.evaluate(() => {
    const css = getComputedStyle(document.documentElement);
    return Object.fromEntries(['page', 'surface', 'panel', 'rail', 'hero-end', 'text', 'muted', 'quiet', 'action', 'action-text', 'focus', 'control-line', 'bar', 'track']
      .map(token => [token, css.getPropertyValue('--' + token).trim()]));
  });
  const luminance = hex => {
    const digits = hex.slice(1);
    const components = digits.length === 3 ? [...digits].map(value => value.repeat(2)) : digits.match(/../g);
    const rgb = components.map(component => {
      const value = parseInt(component, 16) / 255;
      return value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4;
    });
    return rgb[0] * .2126 + rgb[1] * .7152 + rgb[2] * .0722;
  };
  const ratio = ([fg, bg]) => {
    const [dark, light] = [luminance(palette[fg]), luminance(palette[bg])].sort((a, b) => a - b);
    return (light + .05) / (dark + .05);
  };
  const text = [['text', 'page'], ['muted', 'page'], ['muted', 'hero-end'], ['muted', 'rail'],
    ['text', 'surface'], ['muted', 'surface'], ['muted', 'panel'], ['quiet', 'surface'], ['quiet', 'page'],
    ['action-text', 'action'], ['action-text', 'bar']];
  const controls = [['focus', 'page'], ['focus', 'surface'], ['control-line', 'panel'], ['action', 'panel'], ['bar', 'track']];
  const textMin = Math.min(...text.map(ratio));
  const controlsMin = Math.min(...controls.map(ratio));
  assert.ok(textMin >= 4.5);
  assert.ok(controlsMin >= 3);
  return { text: Number(textMin.toFixed(2)), controls: Number(controlsMin.toFixed(2)) };
}

try {
  if (process.env.CAPTURE) {
    const bonuses = await pageAt({ locale: 'ru-RU', viewport: wide });
    await activate(bonuses, 'bonuses');
    await screenshot(bonuses, 'dark-bonuses-ru');
    await bonuses.context().close();
  }
  const desktop = await pageAt({ locale: 'ru-RU', viewport: wide });
  assert.equal(await desktop.locator('h1').textContent(), msg('ru', 'home'));
  const darkContrast = await contrast(desktop);
  await desktop.setViewportSize({ ...wide, height: 1000 });
  await screenshot(desktop, 'dark-overview-ru');
  await desktop.setViewportSize(wide);

  await desktop.keyboard.press('Tab');
  assert.equal(await desktop.locator(':focus').getAttribute('class'), 'skip');
  await desktop.keyboard.press('Enter');
  assert.equal(await desktop.locator(':focus').getAttribute('id'), 'main');
  await desktop.locator('#tab-home').focus();
  await desktop.keyboard.press('ArrowDown');
  assert.equal(await desktop.locator(':focus').getAttribute('id'), 'tab-devices');
  assert.equal(await desktop.locator('#tab-home').getAttribute('aria-selected'), 'true');
  await desktop.keyboard.press('Enter');
  assert.equal(await desktop.locator('#tab-devices').getAttribute('aria-selected'), 'true');
  assert.match(await desktop.locator('.tabs').ariaSnapshot(), /tab "Устройства" \[selected\]/);

  const add = desktop.getByRole('button', { name: msg('ru', 'addDevice') });
  await add.click();
  assert.equal(await desktop.locator(':focus').getAttribute('id'), 'kind');
  await desktop.keyboard.press('Escape');
  await desktop.getByRole('dialog').waitFor({ state: 'hidden' });
  assert.equal(await desktop.locator(':focus').getAttribute('data-action'), 'add');
  for (let i = 0; i < 3; i++) {
    await add.click();
    await desktop.locator('#kind').selectOption('tablet');
    await desktop.getByRole('dialog').getByRole('button', { name: msg('ru', 'addDevice') }).click();
    await waitForRecords(desktop);
  }
  assert.equal(await add.isDisabled(), true);
  assert.equal(await desktop.locator('.item-row').count(), 5);
  for (let i = 0; i < 5; i++) {
    await desktop.locator('[data-action="remove"]').first().click();
    await desktop.getByRole('dialog').getByRole('button', { name: msg('ru', 'remove'), exact: true }).click();
    await waitForRecords(desktop);
  }
  assert.equal(await desktop.locator('.empty strong').textContent(), msg('ru', 'noDevices'));

  await activate(desktop, 'bonuses');
  await desktop.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  await desktop.locator('[data-action="copy"]').click();
  await desktop.waitForFunction(async url => await navigator.clipboard.readText() === url, demo.referralUrl);
  assert.equal(await desktop.locator('#notice').textContent(), msg('ru', 'copied'));
  await desktop.locator('#promo').fill('OTHER');
  await desktop.locator('#promo').press('Enter');
  assert.equal(await desktop.locator('#promo').getAttribute('aria-invalid'), 'true');
  await desktop.locator('#promo').fill('demo50');
  await desktop.locator('#promo').press('Enter');
  assert.equal(await desktop.locator('#promo-result').textContent(), translate('ru', 'promoSuccess', { value: '50' }));
  assert.equal(await desktop.locator('.pulse-light').evaluate(node => getComputedStyle(node).animationName), 'pulse');
  assert.equal(await desktop.locator('#notice').evaluate(node => getComputedStyle(node).transform), 'none');
  await desktop.locator('#promo').press('Enter');
  assert.equal(await desktop.locator('#promo-result').textContent(), msg('ru', 'promoUsed'));
  await activate(desktop, 'home');
  assert.equal(await desktop.getByRole('meter').getAttribute('aria-valuemax'), '170');
  await activate(desktop, 'help');
  await desktop.locator('.faq-list summary').first().press('Enter');
  assert.equal(await desktop.locator('.faq-list details[open]').count(), 1);
  await desktop.goBack();
  assert.equal(await desktop.locator('h1').textContent(), msg('ru', 'home'));

  await activate(desktop, 'profile');
  assert.equal(await desktop.locator('#demo-scenario').count(), 0);
  await desktop.locator('#profile-language').selectOption('ar');
  assert.equal(await desktop.locator('html').getAttribute('dir'), 'rtl');
  assert.equal(await desktop.locator('code').getAttribute('dir'), 'ltr');
  assert.equal(await desktop.locator(':focus').getAttribute('id'), 'profile-language');
  assert.equal(await desktop.getByRole('switch', { name: msg('ar', 'motion') }).count(), 1);
  await desktop.locator('#theme-light').check();
  assert.equal(await desktop.locator('html').getAttribute('data-theme'), 'light');
  await desktop.locator('#motion-switch').uncheck();
  await activate(desktop, 'home');
  assert.equal(await desktop.locator('html').getAttribute('data-motion'), 'off');
  await assertStatic(desktop);
  assert.equal(await desktop.getByRole('meter').getAttribute('aria-valuemax'), '170');
  await desktop.reload();
  await desktop.getByRole('heading', { level: 1 }).waitFor();
  await waitForRecords(desktop);
  assert.equal(await desktop.locator('html').getAttribute('lang'), 'ar');
  assert.equal(await desktop.locator('html').getAttribute('data-theme'), 'light');
  assert.equal(await desktop.locator('html').getAttribute('data-motion'), 'off');
  assert.equal(await desktop.getByRole('meter').getAttribute('aria-valuemax'), '120');
  await desktop.setViewportSize({ width: phone.width, height: 972 });
  await screenshot(desktop, 'rtl-motion-off-ar');

  const mobile = await pageAt({ locale: 'en-GB', viewport: phone, isMobile: true, hasTouch: true });
  await mobile.locator('#top-theme').selectOption('light');
  const lightContrast = await contrast(mobile);
  await mobile.setViewportSize({ width: phone.width, height: 972 });
  await screenshot(mobile, 'light-overview-en');
  await mobile.setViewportSize(phone);
  await mobile.locator('#top-language').selectOption('ar');
  await mobile.locator('#tab-home').focus();
  await mobile.keyboard.press('ArrowLeft');
  assert.equal(await mobile.locator(':focus').getAttribute('id'), 'tab-devices');
  await mobile.locator('#top-theme').selectOption('dark');
  await activate(mobile, 'devices');
  await screenshot(mobile, 'rtl-devices-ar');
  await activate(mobile, 'home');
  for (const tab of ['home', 'devices', 'bonuses', 'help']) {
    await activate(mobile, tab);
    await assertAnimated(mobile);
    assert.equal(await mobile.evaluate(() => window.geometryWorkers.size), 1);
  }
  await activate(mobile, 'profile');
  assert.equal(await mobile.evaluate(() => window.geometryWorkers.size), 0);
  await activate(mobile, 'home');
  await mobile.emulateMedia({ reducedMotion: 'reduce' });
  await mobile.waitForFunction(() => document.documentElement.dataset.motion === 'off');
  await assertStatic(mobile);
  await mobile.emulateMedia({ reducedMotion: 'no-preference' });
  await mobile.waitForFunction(() => document.documentElement.dataset.motion === 'on');
  await mobile.evaluate(() => {
    Object.defineProperty(document, 'hidden', { configurable: true, value: true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await mobile.waitForFunction(() => document.documentElement.dataset.motion === 'paused');
  await assertStatic(mobile);
  await mobile.evaluate(() => {
    delete document.hidden;
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await assertAnimated(mobile);
  await mobile.setViewportSize({ width: phone.width, height: 475 });
  await mobile.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await mobile.waitForFunction(() => document.querySelector('.art').getBoundingClientRect().bottom < 0);
  await mobile.waitForTimeout(100);
  await assertStatic(mobile);
  await mobile.evaluate(() => window.scrollTo(0, 0));
  await assertAnimated(mobile);

  const auto = await pageAt({ locale: 'es-ES', viewport: phone, colorScheme: 'light' }, () => {
    let callback;
    const battery = Object.assign(new EventTarget(), { charging: false, level: .15 });
    Object.defineProperty(navigator, 'getBattery', { value: async () => battery });
    window.chargeDevice = () => {
      battery.charging = true;
      battery.dispatchEvent(new Event('chargingchange'));
    };
    window.Telegram = { WebApp: { platform: 'android', onEvent: (_, handler) => { callback = handler; } } };
    window.setTelegramTheme = theme => {
      window.Telegram.WebApp.colorScheme = theme;
      callback();
    };
  });
  assert.equal(await auto.locator('html').getAttribute('lang'), 'en');
  await auto.waitForFunction(() => document.documentElement.dataset.motion === 'paused');
  await assertStatic(auto);
  await auto.evaluate(() => window.chargeDevice());
  await assertAnimated(auto);
  await auto.locator('#top-theme').selectOption('auto');
  assert.equal(await auto.locator('html').getAttribute('data-theme'), 'light');
  await auto.emulateMedia({ colorScheme: 'dark' });
  await auto.waitForFunction(() => document.documentElement.dataset.theme === 'dark');
  await auto.evaluate(() => window.setTelegramTheme('light'));
  assert.equal(await auto.locator('html').getAttribute('data-theme'), 'light');
  await auto.locator('#top-theme').selectOption('dark');
  await auto.evaluate(() => window.setTelegramTheme('light'));
  assert.equal(await auto.locator('html').getAttribute('data-theme'), 'dark');

  const referral = await pageAt({ locale: 'ar-EG', viewport: phone, isMobile: true, hasTouch: true });
  await referral.locator('#top-theme').selectOption('light');
  await activate(referral, 'bonuses');
  await screenshot(referral, 'light-bonuses-ar');
  await assertShareFallbacks(referral);
  await referral.context().close();

  const fallback = await pageAt({ viewport: phone }, () => { window.Worker = undefined; });
  for (const tab of ['home', 'devices', 'bonuses', 'help']) {
    await activate(fallback, tab);
    await assertAnimated(fallback);
    assert.ok(await fallback.locator('.geometry').evaluate(node => node.width * node.height <= 72_000));
  }
  const fallbackDraws = () => fallback.locator('.geometry').evaluate(node => window.canvasDraws.get(node));
  const firstFallbackDraw = await fallbackDraws();
  await fallback.waitForTimeout(500);
  const fallbackCount = await fallbackDraws() - firstFallbackDraw;
  assert.ok(fallbackCount > 0 && fallbackCount <= 7);
  const disposedDraws = () => fallback.evaluate(() =>
    [...window.canvasDraws].filter(([node]) => !node.isConnected).map(([, count]) => count));
  const oldCanvases = await disposedDraws();
  assert.ok(oldCanvases.length);
  await fallback.waitForTimeout(230);
  assert.deepEqual(await disposedDraws(), oldCanvases);
  await fallback.emulateMedia({ reducedMotion: 'reduce' });
  await assertStatic(fallback);
  await fallback.context().close();

  const brokenWorker = await pageAt({ viewport: phone }, () => {
    window.Worker = class extends Worker {
      constructor(...args) {
        super(...args);
        queueMicrotask(() => this.dispatchEvent(new ErrorEvent('error', { cancelable: true })));
      }
    };
  });
  await assertAnimated(brokenWorker);
  assert.ok(await brokenWorker.locator('.geometry').evaluate(node => window.canvasDraws.has(node)));
  await brokenWorker.context().close();

  const customerServer = await startPreview({ port: 0 });
  try {
    const customer = await fetch(previewUrl(customerServer) + '?mode=development');
    assert.equal(customer.status, 200);
    assert.ok(!(await customer.text()).includes('data-preview="development"'));
  } finally {
    customerServer.close();
  }
  const dataPage = await pageAt({ locale: 'en-GB', viewport: wide, reducedMotion: 'reduce' }, undefined,
    base + '?mode=development');
  await checkDataScenarios(dataPage);
  await dataPage.context().close();

  const notificationPage = await pageAt({ locale: 'en-GB', viewport: wide, reducedMotion: 'reduce' });
  await checkNotificationChoices(notificationPage);
  await notificationPage.context().close();

  const helpPage = await pageAt({ locale: 'ru-RU', viewport: wide, reducedMotion: 'reduce' });
  await checkHelpKeyboard(helpPage);
  await helpPage.context().close();

  let layouts = 0;
  let subscriptionLayouts = 0;
  let referralLayouts = 0;
  let notificationLayouts = 0;
  let notificationAutoLayouts = 0;
  let helpLayouts = 0;
  let helpAutoLayouts = 0;
  let accessibilityScans = 0;
  const incompleteRules = new Set();
  async function scan(matrix, label, locale, theme, screen, scenario = 'default') {
    const { violations, incomplete } = await axe.scan(matrix, { locale, theme, screen, scenario });
    assert.deepEqual(violations, [], label);
    incomplete.forEach(node => incompleteRules.add(node.rule));
    accessibilityScans++;
  }
  for (const settings of [
    { viewport: wide }, { viewport: phone }, { viewport: { width: 320, height: 740 } },
    { viewport: { width: 320, height: 740 }, scaleText: true },
  ]) {
    const narrow = settings.viewport.width < 760;
    const matrix = await pageAt({
      viewport: settings.viewport, isMobile: narrow, hasTouch: narrow, reducedMotion: 'reduce', colorScheme: 'light',
    });
    if (settings.scaleText) await matrix.addStyleTag({ content: ':root { font-size: 200% !important; }' });
    const scanAccessibility = settings.viewport.width === phone.width;
    if (scanAccessibility) await matrix.addScriptTag({ path: axeSource });
    for (const language of Object.keys(languages)) {
      await matrix.locator('#top-language').selectOption(language);
      for (const theme of ['dark', 'light']) {
        await matrix.locator('#top-theme').selectOption(theme);
        for (const tab of allScreens) {
          const label = `${language} / ${theme} / ${tab} / ${settings.viewport.width} / ${settings.scaleText ? '200%' : '100%'}`;
          try { await activate(matrix, tab); }
          catch (error) { throw new Error(label, { cause: error }); }
          assert.equal(await matrix.locator('h1').textContent(), msg(language, details[tab] ?? tab));
          await noOverflow(matrix, label);
          layouts++;
          if (tab === 'bonuses') {
            await assertReferralLayout(matrix, language, label);
            referralLayouts++;
          }
          if (tab === 'plans') {
            await assertDeviceLayout(matrix, language, settings.scaleText, label);
            subscriptionLayouts++;
          }
          if (tab === 'profile') {
            assert.equal(await matrix.locator('html').getAttribute('data-theme'), theme, label);
            assert.equal(await matrix.locator('html').getAttribute('data-motion'), 'off', label);
            await assertNotificationLayout(matrix, language, label);
            notificationLayouts++;
          }
          if (scanAccessibility) await scan(matrix, label, language, theme, tab);
          if (tab === 'help') {
            await inspectExpandedHelp(matrix, language, label);
            helpLayouts++;
            if (scanAccessibility) await scan(matrix, label + ' / expanded FAQ', language, theme, tab, 'expanded FAQ');
            if (scanAccessibility && language === 'ar' && theme === 'light' && process.env.CAPTURE) {
              await matrix.getByText(msg(language, 'faqRefunds'), { exact: true }).evaluate(node =>
                node.scrollIntoView({ block: 'start' }));
              await screenshot(matrix, 'help-ar-light-refunds-privacy');
            }
          }
        }
      }
      await matrix.locator('#top-theme').selectOption('auto');
      await activate(matrix, 'profile');
      const label = `${language} / auto / profile / ${settings.viewport.width} / ${settings.scaleText ? '200%' : '100%'}`;
      assert.equal(await matrix.locator('html').getAttribute('data-theme'), 'light', label);
      assert.equal(await matrix.locator('html').getAttribute('data-motion'), 'off', label);
      await noOverflow(matrix, label);
      await assertNotificationLayout(matrix, language, label);
      notificationAutoLayouts++;
      if (scanAccessibility) await scan(matrix, label, language, 'auto', 'profile');
      await activate(matrix, 'help');
      const helpLabel = label.replace('/ profile /', '/ help /');
      assert.equal(await matrix.locator('html').getAttribute('data-theme'), 'light', helpLabel);
      await inspectExpandedHelp(matrix, language, helpLabel);
      helpAutoLayouts++;
      if (scanAccessibility) await scan(matrix, helpLabel + ' / expanded FAQ', language, 'auto', 'help', 'expanded FAQ');
    }
    await matrix.context().close();
  }

  await Promise.all([desktop, mobile, auto].map(testPage => testPage.context().close()));
  assert.equal(layouts, 216);
  assert.equal(subscriptionLayouts, 24);
  assert.equal(referralLayouts, 24);
  assert.equal(notificationLayouts, 24);
  assert.equal(notificationAutoLayouts, 12);
  assert.equal(helpLayouts, 24);
  assert.equal(helpAutoLayouts, 12);
  assert.equal(accessibilityScans, 66);
  const artworkContrast = await measureArtContrast(browser, base);
  assert.deepEqual(issues, []);
  const axeEvidence = await axe.write();
  await report('chromium.json', {
    commit,
    browser: browser.version(),
    node: process.version,
    layouts, subscriptionLayouts, referralLayouts, notificationLayouts, notificationAutoLayouts, helpLayouts, helpAutoLayouts,
    darkContrast, lightContrast, artworkContrast,
    accessibility: { scans: accessibilityScans, violations: 0, manualReview: [...incompleteRules].sort() },
    axeEvidence,
    functionality: 'PASS: supplied subscription, traffic, devices and payment states, device button selection and focus, configurable quotes and stale quote rejection, developer-only scenarios, zero versus unknown, retry, routes and Back, keyboard and skip link, dialog focus and device lifecycle, promo/Pulse, invitation link, native-share mock, and clipboard/manual fallbacks, FAQ, saved settings, RTL, Auto, worker and fallback frames and reduced motion; simulated visibility/battery and offscreen pause',
    notifications: 'PASS: explicit keyboard choices, focus, no requests or storage changes on selection, navigation and locale/theme retention, reload reset, unaffected offers and subscription controls',
    help: 'PASS: six localized native disclosures, keyboard and focus, tab navigation and Back, expanded reflow, no requests or storage changes on open or close',
  });
} finally {
  await browser.close();
  server.close();
}
