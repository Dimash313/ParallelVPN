import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';
import { languages, translate } from './locale.mjs';
import { artifactDirectory, launchPinnedBrowser, report, verifyCiHead } from './browser-tools.mjs';
import { measureArtContrast } from './contrast-check.mjs';
import { previewUrl, startPreview } from './serve.mjs';

const commit = verifyCiHead();
const require = createRequire(import.meta.url);
const axeSource = require.resolve('axe-core/axe.min.js');
const browser = await launchPinnedBrowser();
const server = await startPreview({ port: 0 });
const base = previewUrl(server);
assert.equal(server.address().address, '127.0.0.1');
const tabs = ['home', 'devices', 'bonuses', 'help', 'profile'];
const wide = { width: 1440, height: 900 };
const phone = { width: 390, height: 844 };
const issues = [];
const appOrigin = new URL(base).origin;
const msg = (lang, key) => translate(lang, key);

async function pageAt(options, init) {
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
  });
  const res = await page.goto(base, { waitUntil: 'load' });
  assert.equal(res.status(), 200);
  await page.getByRole('heading', { level: 1 }).waitFor();
  return page;
}

async function activate(page, tab) {
  await page.locator('#tab-' + tab).click();
  await page.locator('#panel-' + tab + ' h1').waitFor();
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

async function screenshot(page, name) {
  if (!process.env.CAPTURE) return;
  await mkdir(artifactDirectory, { recursive: true });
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
    ['text', 'surface'], ['muted', 'surface'], ['quiet', 'surface'], ['quiet', 'page'], ['action-text', 'action'], ['action-text', 'bar']];
  const controls = [['focus', 'page'], ['focus', 'surface'], ['control-line', 'panel'], ['bar', 'track']];
  const textMin = Math.min(...text.map(ratio));
  const controlsMin = Math.min(...controls.map(ratio));
  assert.ok(textMin >= 4.5);
  assert.ok(controlsMin >= 3);
  return { text: Number(textMin.toFixed(2)), controls: Number(controlsMin.toFixed(2)) };
}

try {
  const desktop = await pageAt({ locale: 'ru-RU', viewport: wide });
  assert.equal(await desktop.locator('h1').textContent(), msg('ru', 'home'));
  const darkContrast = await contrast(desktop);
  await screenshot(desktop, 'dark-overview-ru');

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
  }
  assert.equal(await add.isDisabled(), true);
  assert.equal(await desktop.locator('.item-row').count(), 5);
  for (let i = 0; i < 5; i++) {
    await desktop.locator('[data-action="remove"]').first().click();
    await desktop.getByRole('dialog').getByRole('button', { name: msg('ru', 'remove'), exact: true }).click();
  }
  assert.equal(await desktop.locator('.empty strong').textContent(), msg('ru', 'noDevices'));

  await activate(desktop, 'bonuses');
  await desktop.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  await desktop.locator('[data-action="copy"]').click();
  assert.equal(await desktop.evaluate(() => navigator.clipboard.readText()), 'PARA-DEMO');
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

  const fallback = await pageAt({ viewport: phone }, () => { window.Worker = undefined; });
  await assertAnimated(fallback);
  await activate(fallback, 'devices');
  await assertAnimated(fallback);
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

  let layouts = 0;
  let accessibilityScans = 0;
  const incompleteRules = new Set();
  for (const settings of [
    { viewport: wide }, { viewport: phone }, { viewport: { width: 320, height: 740 } },
    { viewport: { width: 320, height: 740 }, scaleText: true },
  ]) {
    const narrow = settings.viewport.width < 760;
    const matrix = await pageAt({ viewport: settings.viewport, isMobile: narrow, hasTouch: narrow, reducedMotion: 'reduce' });
    if (settings.scaleText) await matrix.addStyleTag({ content: ':root { font-size: 200% !important; }' });
    const scanAccessibility = settings.viewport.width === phone.width;
    if (scanAccessibility) await matrix.addScriptTag({ path: axeSource });
    for (const language of Object.keys(languages)) {
      await matrix.locator('#top-language').selectOption(language);
      for (const theme of ['dark', 'light']) {
        await matrix.locator('#top-theme').selectOption(theme);
        for (const tab of tabs) {
          const label = `${language} / ${theme} / ${tab} / ${settings.viewport.width} / ${settings.scaleText ? '200%' : '100%'}`;
          try { await activate(matrix, tab); }
          catch (error) { throw new Error(label, { cause: error }); }
          assert.equal(await matrix.locator('h1').textContent(), msg(language, tab));
          await noOverflow(matrix, label);
          layouts++;
          if (scanAccessibility) {
            const { violations, incomplete } = await matrix.evaluate(() => window.axe.run({
              runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] },
            }));
            assert.deepEqual(violations.map(rule => ({ id: rule.id, nodes: rule.nodes.map(node => node.target) })), [], label);
            incomplete.forEach(rule => incompleteRules.add(rule.id));
            accessibilityScans++;
          }
        }
      }
    }
    await matrix.context().close();
  }

  await Promise.all([desktop, mobile, auto].map(testPage => testPage.context().close()));
  assert.equal(layouts, 120);
  assert.equal(accessibilityScans, 30);
  const artworkContrast = await measureArtContrast(browser, base);
  assert.deepEqual(issues, []);
  await report('chromium.json', {
    commit,
    browser: browser.version(),
    node: process.version,
    layouts, darkContrast, lightContrast, artworkContrast,
    accessibility: { scans: accessibilityScans, violations: 0, manualReview: [...incompleteRules].sort() },
    functionality: 'PASS: routes and Back, keyboard and skip link, dialog focus and device lifecycle, promo/Pulse and clipboard, FAQ, saved settings, RTL, Auto, worker and fallback frames and reduced motion; simulated visibility/battery and offscreen pause',
  });
} finally {
  await browser.close();
  server.close();
}
