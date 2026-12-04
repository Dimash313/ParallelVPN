import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdir, writeFile } from 'node:fs/promises';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { createAxeEvidence, launchPinnedBrowser, verifyCiHead } from '../../design/preview/browser-tools.mjs';
import { measureWebLeadContrast } from '../../design/preview/contrast-check.mjs';
import { translate } from '../../design/preview/locale.mjs';
import { copy, supportTopics } from './copy.mjs';
import { startWebPreview } from './serve.mjs';

const require = createRequire(new URL('../../design/preview/browser-tools.mjs', import.meta.url));
const commit = verifyCiHead();
const server = await startWebPreview({ port: 0 });
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await launchPinnedBrowser();
const errors = [];
const output = process.env.EVIDENCE_DIR;
const axe = createAxeEvidence({
  surface: 'web', commit, browser: browser.version(), directory: output,
  tags: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'],
});
const routeNames = { '/': 'site', '/cabinet/': 'cabinet', '/connect/': 'connect' };
const screenshotsByWidth = {
  1440: ['site-ru-dark', 'cabinet-en-dark', 'connect-ru-dark'],
  390: ['cabinet-ar-light', 'connect-ar-light'],
};
let layouts = 0;
let scans = 0;
let notificationLayouts = 0;
let notificationReflows = 0;
let supportLayouts = 0;
let supportReflows = 0;
let supportScans = 0;
const manualReview = new Set();
const supportManualReview = new Set();
const leadContrast = [];

async function inspectNotifications(page, language, status = 'marketingUnset') {
  const msg = key => translate(language, key);
  const section = page.locator('#settings').getByRole('region', { name: msg('notifications'), exact: true });
  await section.waitFor();
  assert.ok(await section.getByRole('heading', { name: msg('serviceNotices'), exact: true }).isVisible());
  assert.ok(await section.getByText(msg('serviceNoticesHint'), { exact: true }).isVisible());
  const choices = section.getByRole('group', { name: msg('marketingNotices'), exact: true });
  assert.equal(await choices.getByRole('radio').count(), 2);
  assert.ok(await choices.getByText(msg('marketingHint'), { exact: true }).isVisible());
  assert.ok(await choices.getByText(msg('marketingDemo'), { exact: true }).isVisible());
  for (const [label, selected] of [['marketingEnable', 'marketingOptedIn'], ['marketingDisable', 'marketingOptedOut']]) {
    const choice = choices.getByRole('radio', { name: msg(label), exact: true });
    assert.equal(await choice.isChecked(), status === selected);
    assert.ok(await choice.evaluate(input => {
      const caption = input.nextElementSibling;
      return input.getBoundingClientRect().height >= 44 && caption.scrollWidth <= caption.clientWidth + 1;
    }));
  }
  assert.equal(await section.getByRole('status').textContent(), msg(status));
}

async function verifyLocalChoices(page) {
  const context = page.context();
  const stored = () => page.evaluate(() => ({
    local: Object.entries(localStorage), session: Object.entries(sessionStorage), cookies: document.cookie,
  }));
  const records = () => page.locator('[data-record]').evaluateAll(items => items.map(item => item.innerHTML));
  const before = await stored();
  const cookies = await context.cookies();
  const beforeRecords = await records();
  const requests = [];
  const recordRequest = request => requests.push(request.url());
  context.on('request', recordRequest);
  try {
    await page.locator('#fixture').focus();
    await page.keyboard.press('Tab');
    assert.equal(await page.locator(':focus').getAttribute('value'), 'opted_in');
    assert.equal(await page.locator(':focus').evaluate(input =>
      getComputedStyle(input.nextElementSibling).outlineStyle), 'solid');
    await page.keyboard.press('Space');
    await inspectNotifications(page, 'en', 'marketingOptedIn');
    await page.keyboard.press('ArrowDown');
    assert.equal(await page.locator(':focus').getAttribute('value'), 'opted_out');
    await inspectNotifications(page, 'en', 'marketingOptedOut');
    await page.keyboard.press('ArrowUp');
    await inspectNotifications(page, 'en', 'marketingOptedIn');
    await page.getByRole('radio', { name: translate('en', 'marketingDisable'), exact: true }).check();
    await inspectNotifications(page, 'en', 'marketingOptedOut');
    assert.deepEqual(await stored(), before);
    assert.deepEqual(await context.cookies(), cookies);
    assert.deepEqual(await records(), beforeRecords);
    assert.deepEqual(requests, []);
  } finally {
    context.off('request', recordRequest);
  }
}

async function inspectAxe(page, label, review, locale, theme, scenario) {
  const { violations, incomplete } = await axe.scan(page, { locale, theme, scenario });
  assert.deepEqual(violations, [], label);
  incomplete.forEach(node => review.add(node.rule));
}

async function supportState(page) {
  return page.evaluate(() => ({
    url: location.href, historyLength: history.length, historyState: history.state,
    local: Object.entries(localStorage), session: Object.entries(sessionStorage), cookies: document.cookie,
    writes: window.supportStorageWrites,
    records: [...document.querySelectorAll('[data-record]')].map(record => record.outerHTML),
    controls: [...document.querySelectorAll('#builder input, #settings input, #settings select')]
      .map(control => [control.name, control.id, control.value, control.checked]),
    marketing: document.querySelector('#marketing-status')?.textContent,
  }));
}

async function verifySupport(page, language, label) {
  const messages = copy[language];
  const section = page.getByRole('region', { name: messages.support, exact: true });
  const topics = section.locator('details');
  const open = section.locator('details[open]');
  assert.equal(await section.getAttribute('id'), 'support', label);
  assert.ok(await section.getByText(messages.supportText, { exact: true }).isVisible(), label);
  assert.equal(await topics.count(), supportTopics.length, label);
  assert.equal(await open.count(), 0, label);
  assert.equal(await section.locator('a, form, button, input, select, textarea, [tabindex], [contenteditable]').count(), 0, label);

  const context = page.context();
  const before = await supportState(page);
  const cookies = await context.cookies();
  const requests = [];
  const recordRequest = request => requests.push(request.url());
  context.on('request', recordRequest);
  const recordChanges = await page.evaluateHandle(() => {
    const state = { count: 0, observer: new MutationObserver(records => { state.count += records.length; }) };
    for (const node of document.querySelectorAll('[data-record], #settings, #builder')) {
      state.observer.observe(node, { attributes: true, childList: true, characterData: true, subtree: true });
    }
    return state;
  });
  try {
    await topics.first().locator('summary').focus();
    await page.keyboard.press('Shift+Tab');
    for (const [index, topic] of supportTopics.entries()) {
      const details = topics.nth(index);
      const summary = details.locator(':scope > summary');
      const answer = details.locator(':scope > p');
      assert.equal((await summary.textContent()).trim(), messages[`question${topic}`], label);
      assert.equal(await answer.textContent(), messages[`answer${topic}`], label);
      assert.equal(await answer.locator('*').count(), 0, label);
      assert.equal(await answer.isVisible(), false, label);
      await page.keyboard.press('Tab');
      assert.ok(await summary.evaluate(node => {
        const style = getComputedStyle(node);
        return node === document.activeElement && node.matches(':focus-visible') &&
          style.outlineStyle === 'solid' && parseFloat(style.outlineWidth) > 0;
      }), `${label} ${topic} keyboard focus`);
      await page.keyboard.press(index % 2 ? 'Space' : 'Enter');
      assert.equal(await details.getAttribute('open'), '', label);
      assert.ok(await answer.isVisible(), label);
    }
    assert.equal(await open.count(), supportTopics.length, label);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), label);
    assert.ok(await section.locator('summary, details > p').evaluateAll(elements =>
      elements.every(node => node.scrollWidth <= node.clientWidth + 1 && node.getBoundingClientRect().width > 0)), label);
    assert.deepEqual(await supportState(page), before, label);
    for (let index = supportTopics.length - 1; index >= 0; index--) {
      const details = topics.nth(index);
      assert.ok(await details.locator('summary').evaluate(node => node === document.activeElement), label);
      await page.keyboard.press(index % 2 ? 'Enter' : 'Space');
      assert.equal(await details.getAttribute('open'), null, label);
      assert.equal(await details.locator('p').isVisible(), false, label);
      if (index) await page.keyboard.press('Shift+Tab');
    }
    assert.deepEqual(await supportState(page), before, label);
    assert.deepEqual(await context.cookies(), cookies, label);
    assert.deepEqual(requests, [], label);
    assert.equal(await recordChanges.evaluate(({ count, observer }) => count + observer.takeRecords().length), 0, label);
  } finally {
    await recordChanges.evaluate(({ observer }) => observer.disconnect());
    await recordChanges.dispose();
    context.off('request', recordRequest);
  }
}

try {
  const denied = await fetch(base + '/AGENTS.md');
  assert.equal(denied.status, 404);
  assert.equal((await fetch(base + '/cabinet', { redirect: 'manual' })).headers.get('location'), '/cabinet/');
  const connectRedirect = await fetch(base + '/connect', { redirect: 'manual' });
  assert.equal(connectRedirect.status, 308);
  assert.equal(connectRedirect.headers.get('location'), '/connect/');
  assert.match((await fetch(base)).headers.get('content-security-policy'), /connect-src 'none'/);
  for (const width of [1440, 390, 320]) {
    const page = await browser.newPage({ viewport: { width, height: width === 1440 ? 1000 : 900 }, reducedMotion: 'reduce' });
    if (width === 390) await page.addInitScript({ path: require.resolve('axe-core/axe.min.js') });
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
    page.on('request', request => {
      if (!request.url().startsWith(base + '/') || ['fetch', 'xhr'].includes(request.resourceType())) errors.push(request.url());
    });
    await page.goto(base);
    assert.equal(await page.locator('html').getAttribute('lang'), 'ru');
    const load = () => page.waitForFunction(() => !document.querySelector('[aria-busy="true"]'));
    const change = (id, value) => page.locator('#' + id).selectOption(value);
    async function capture(name, section) {
      if (!output) return;
      await mkdir(output, { recursive: true });
      await page.evaluate(anchor => {
        document.activeElement?.blur();
        if (anchor) document.getElementById(anchor).scrollIntoView();
        else scrollTo(0, 0);
      }, section);
      await page.screenshot({ path: resolve(output, name + '.png'), animations: 'disabled' });
    }
    async function inspectConnect(language) {
      const messages = copy[language];
      const main = page.getByRole('main');
      const platform = main.getByRole('combobox', { name: messages.connectPlatform, exact: true });
      const compatibility = main.locator('[data-connect-compatibility="unverified"]');
      const access = main.locator('[data-connect-access="unknown"]');
      assert.ok(await main.getByRole('heading', { level: 1, name: messages.connect, exact: true }).isVisible());
      assert.equal(await platform.getAttribute('id'), 'connect-platform');
      assert.ok(await compatibility.filter({ hasText: messages.connectCompatibilityUnverified }).isVisible());
      assert.ok(await access.filter({ hasText: messages.connectAccessUnknown }).isVisible());
      assert.equal(await page.locator('.routes [aria-current="page"]').getAttribute('href'), '/connect/');
      const links = await main.getByRole('link', { name: /\S/ }).evaluateAll(anchors =>
        anchors.map(anchor => anchor.getAttribute('href')).sort());
      assert.deepEqual(links, ['/', '/cabinet/']);
      assert.equal(await main.locator('form, [data-record], a[download], #support, .faq-list, details').count(), 0);
    }
    async function inspect(route, language, theme, renderedTheme = theme, scale = 100) {
      await load();
      await page.locator('h1').waitFor();
      const label = `${route} ${language} ${theme} @ ${width} / ${scale}%`;
      assert.equal(await page.locator('html').getAttribute('lang'), language, label);
      assert.equal(await page.locator('html').getAttribute('dir'), language === 'ar' ? 'rtl' : 'ltr', label);
      assert.equal(await page.locator('html').getAttribute('data-motion'), 'off', label);
      assert.equal(await page.locator('html').getAttribute('data-theme'), renderedTheme, label);
      assert.equal(await page.locator('h1').count(), 1, label);
      await page.waitForFunction(() => [...document.querySelectorAll('[data-brand]')].every(img => img.complete && img.naturalWidth > 0));
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), label);
      assert.ok(await page.locator('a[href]').evaluateAll(anchors => anchors.every(a => a.origin === location.origin)), label);
      if (route === '/connect/') await inspectConnect(language);
      if (route === '/cabinet/') {
        await inspectNotifications(page, language);
        notificationLayouts++;
        if (scale === 200) notificationReflows++;
      } else {
        assert.equal(await page.locator('#notifications-title, input[name="marketing-notices"]').count(), 0, label);
      }
      layouts++;
      if (width === 390) {
        await inspectAxe(page, label, manualReview, language, theme, 'default');
        scans++;
      }
    }
    for (const [route, name] of Object.entries(routeNames)) {
      await page.goto(base + route);
      for (const language of ['ru', 'en', 'ar']) {
        await change('language', language);
        for (const theme of ['dark', 'light']) {
          await change('theme', theme);
          await inspect(route, language, theme);
          if (width === 390 && route === '/') leadContrast.push(await measureWebLeadContrast(page, language, theme));
          const screenshot = `${name}-${language}-${theme}`;
          if (screenshotsByWidth[width]?.includes(screenshot)) await capture(screenshot);
        }
        if (route === '/connect/' || route === '/cabinet/') {
          await page.emulateMedia({ colorScheme: 'dark' });
          await change('theme', 'auto');
          await inspect(route, language, 'auto', 'dark');
        }
      }
    }
    if (width === 1440) {
      await page.goto(base);
      await change('language', 'en');
      await page.reload();
      await load();
      await page.keyboard.press('Tab');
      assert.equal(await page.locator(':focus').getAttribute('href'), '#main');
      await page.keyboard.press('Enter');
      assert.equal(await page.locator(':focus').getAttribute('id'), 'main');
      await page.locator('input[name="days"][value="360"]').check();
      await page.locator('input[name="devices"][value="10"]').check();
      await load();
      assert.equal(await page.locator('[data-quote-term]').textContent(), '360 days');
      assert.equal(await page.locator('[data-quote-devices]').textContent(), '10');
      assert.equal(await page.locator('[data-quote-price]').textContent(), 'Not configured');
      assert.equal(await page.locator('[data-quote-traffic]').textContent(), 'Not configured');
      await change('theme', 'dark');
      await capture('builder-en-dark', 'builder');
      await page.locator('details summary').first().press('Enter');
      assert.equal(await page.locator('details[open]').count(), 1);
      await page.locator('.routes a[href="/cabinet/"]').click();
      await load();
      assert.equal(await page.locator('[data-lifecycle]').getAttribute('data-lifecycle'), 'active');
      assert.equal(await page.locator('[data-record="devices"] li').count(), 2);
      assert.equal(await page.locator('[data-record="payments"] li').count(), 3);
      await change('fixture', 'zero');
      await load();
      assert.equal(await page.getByRole('meter').getAttribute('aria-valuenow'), '0');
      await change('fixture', 'unknown');
      await load();
      assert.equal(await page.getByRole('meter').count(), 0);
      assert.equal(await page.locator('[data-record="traffic"] [data-state="unknown"]').count(), 1);
      await change('fixture', 'stale');
      await load();
      assert.equal(await page.locator('[data-record="traffic"] [data-state="stale"]').count(), 1);
      assert.equal(await page.getByRole('meter').getAttribute('aria-valuenow'), '24');
      await change('profile-language', 'ar');
      await change('profile-theme', 'auto');
      await page.emulateMedia({ colorScheme: 'dark' });
      await page.locator('html[data-theme="dark"]').waitFor();
      await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'no-preference' });
      await page.locator('html[data-theme="light"][data-motion="on"]').waitFor();
      await page.locator('.cabinet-hero').scrollIntoViewIfNeeded();
      const frame = () => {
        const probe = new OffscreenCanvas(24, 24).getContext('2d');
        probe.drawImage(document.querySelector('.geometry'), 0, 0, 24, 24);
        return probe.getImageData(0, 0, 24, 24).data.join(',');
      };
      const before = await page.evaluate(frame);
      await page.waitForFunction(first => {
        const probe = new OffscreenCanvas(24, 24).getContext('2d');
        probe.drawImage(document.querySelector('.geometry'), 0, 0, 24, 24);
        return probe.getImageData(0, 0, 24, 24).data.join(',') !== first;
      }, before);
      await page.locator('#motion').uncheck();
      await page.locator('html[data-motion="off"]').waitFor();
      await page.reload();
      assert.equal(await page.locator('html').getAttribute('lang'), 'ar');
      assert.equal(await page.locator('#theme').inputValue(), 'auto');
      assert.equal(await page.locator('#motion').isChecked(), false);

      await page.locator('.routes a[href="/connect/"]').click();
      await page.waitForURL(base + '/connect/');
      await page.locator('html[lang="ar"][dir="rtl"][data-theme="light"][data-motion="off"]').waitFor();
      assert.equal(await page.locator('#theme').inputValue(), 'auto');
      await page.emulateMedia({ colorScheme: 'dark' });
      await page.locator('html[data-theme="dark"][data-motion="off"]').waitFor();
      await page.keyboard.press('Tab');
      assert.equal(await page.locator(':focus').getAttribute('href'), '#main');
      await page.keyboard.press('Enter');
      assert.equal(await page.locator(':focus').getAttribute('id'), 'main');
      const platform = page.locator('#connect-platform');
      const selectedName = page.locator('[data-connect-compatibility="unverified"] bdi');
      assert.equal(await platform.inputValue(), '');
      assert.equal(await selectedName.textContent(), '');
      const platforms = await platform.locator('option[value]:not([value=""])').evaluateAll(options =>
        options.map(option => option.value));
      assert.deepEqual([...platforms].sort(), ['android', 'ios', 'linux', 'macos', 'windows']);
      await platform.press('ArrowDown');
      assert.equal(await platform.inputValue(), platforms[0]);
      assert.equal(await selectedName.textContent(), await platform.locator('option:checked').textContent());
      for (const value of platforms) {
        await platform.selectOption(value);
        assert.equal(await platform.inputValue(), value);
        assert.equal(await selectedName.textContent(), await platform.locator('option:checked').textContent());
        await inspectConnect('ar');
      }
      assert.equal(page.url(), base + '/connect/#main');

      const main = page.getByRole('main');
      await main.locator('a[href="/"]').press('Enter');
      await page.waitForURL(base + '/');
      await page.locator('.routes a[href="/connect/"]').click();
      await page.waitForURL(base + '/connect/');
      await main.locator('a[href="/cabinet/"]').press('Enter');
      await page.waitForURL(base + '/cabinet/');
      await page.locator('#motion').check();
      await page.locator('.routes a[href="/connect/"]').click();
      await page.locator('html[data-motion="on"]').waitFor();
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.locator('html[data-motion="off"]').waitFor();

      await page.goto(base + '/cabinet/#settings');
      await change('profile-language', 'en');
      await load();
      await page.waitForFunction(() => [...document.querySelectorAll('[data-brand]')].every(img => img.complete));
      await inspectNotifications(page, 'en');
      await capture('cabinet-notifications-en-dark-unset', 'notifications-title');
      await verifyLocalChoices(page);

      await page.locator('.cabinet-links a[href="#subscription"]').click();
      assert.equal(await page.locator('[data-lifecycle]').getAttribute('data-lifecycle'), 'active');
      await page.locator('.cabinet-links a[href="#settings"]').click();
      await inspectNotifications(page, 'en', 'marketingOptedOut');
      await change('profile-language', 'ar');
      assert.equal(await page.locator(':focus').getAttribute('id'), 'profile-language');
      await change('profile-theme', 'light');
      await inspectNotifications(page, 'ar', 'marketingOptedOut');
      await change('profile-theme', 'auto');
      await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'no-preference' });
      await page.locator('html[dir="rtl"][data-theme="light"][data-motion="on"]').waitFor();
      await page.locator('#motion').uncheck();
      await page.locator('html[data-motion="off"]').waitFor();
      await inspectNotifications(page, 'ar', 'marketingOptedOut');
      await change('fixture', 'unknown');
      await load();
      assert.equal(await page.locator('[data-record="traffic"] [data-state="unknown"]').count(), 1);
      await inspectNotifications(page, 'ar', 'marketingOptedOut');
      await page.setViewportSize({ width: 390, height: 900 });
      await capture('cabinet-notifications-ar-light-opted-out', 'notifications-title');

      const saved = () => page.evaluate(() => JSON.parse(localStorage.getItem('parallelvpn-web.preferences')));
      const expected = { language: 'ar', theme: 'auto', motion: false };
      assert.deepEqual(await saved(), expected);
      await page.reload();
      await load();
      assert.deepEqual(await saved(), expected);
      assert.equal(await page.locator('#fixture').inputValue(), 'default');
      await inspectNotifications(page, 'ar');
      await page.getByRole('radio', { name: translate('ar', 'marketingEnable'), exact: true }).check();
      await inspectNotifications(page, 'ar', 'marketingOptedIn');
      await page.locator('.routes a[href="/"]').click();
      await page.locator('#builder').waitFor();
      await load();
      assert.equal(await page.locator('#notifications-title').count(), 0);
      assert.equal(await page.locator('input[name="days"]').count(), 4);
      assert.equal(await page.locator('input[name="devices"]').count(), 10);
      await page.locator('.routes a[href="/cabinet/"]').click();
      await inspectNotifications(page, 'ar');
    }
    if (width === 320) {
      for (const route of Object.keys(routeNames)) {
        await page.locator(`.routes a[href="${route}"]`).click();
        await page.addStyleTag({ content: 'html { font-size: 200% }' });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), route);
        if (route === '/cabinet/') {
          for (const language of ['ru', 'en', 'ar']) {
            await change('language', language);
            for (const theme of ['dark', 'light', 'auto']) {
              await change('theme', theme);
              await inspect(route, language, theme, theme === 'auto' ? 'dark' : theme, 200);
            }
          }
        }
      }
    }
    if (width === 390 || width === 320) {
      await page.addInitScript(() => {
        window.supportStorageWrites = 0;
        for (const method of ['setItem', 'removeItem', 'clear']) {
          const invoke = Storage.prototype[method];
          Storage.prototype[method] = function (...args) {
            window.supportStorageWrites++;
            return invoke.apply(this, args);
          };
        }
      });
      const reflow = width === 320;
      const colorScheme = reflow ? 'light' : 'dark';
      const screenshotThemes = reflow ? { ar: 'auto' } : { ru: 'dark', en: 'light', ar: 'auto' };
      await page.emulateMedia({ colorScheme });
      for (const route of ['/', '/cabinet/']) {
        await page.goto(base + route + '#support');
        assert.equal(await page.evaluate(() => window.supportStorageWrites), 0);
        if (reflow) await page.addStyleTag({ content: 'html { font-size: 200% }' });
        assert.deepEqual(await page.locator('footer nav a').evaluateAll(links => links.map(link => link.getAttribute('href'))),
          ['/#support', '/#privacy', '/#terms']);
        if (route === '/') {
          assert.equal(await page.locator('main #privacy, main #terms').count(), 2);
          await page.locator('input[name="days"][value="360"]').check();
          await page.locator('input[name="devices"][value="10"]').check();
        } else {
          assert.equal(await page.locator('.cabinet-links a[href="#support"]').count(), 1);
          await change('fixture', 'stale');
          await page.locator('input[name="marketing-notices"][value="opted_out"]').check();
        }
        await load();
        for (const language of ['ru', 'en', 'ar']) {
          await change('language', language);
          for (const theme of ['dark', 'light', 'auto']) {
            await change('theme', theme);
            const label = `${route} support ${language} ${theme} @ ${width} / ${reflow ? 200 : 100}%`;
            const html = page.locator('html');
            assert.equal(await html.getAttribute('lang'), language, label);
            assert.equal(await html.getAttribute('dir'), language === 'ar' ? 'rtl' : 'ltr', label);
            assert.equal(await html.getAttribute('data-theme'), theme === 'auto' ? colorScheme : theme, label);
            assert.equal(await html.evaluate(node => getComputedStyle(node).fontSize), reflow ? '32px' : '16px', label);
            await page.waitForFunction(() => [...document.querySelectorAll('[data-brand]')].every(img => img.complete));
            await verifySupport(page, language, label);
            const screenshot = output && theme === screenshotThemes[language];
            if (!reflow || screenshot) {
              const section = page.locator('#support');
              const expand = open => section.locator('details').evaluateAll((topics, open) => {
                for (const topic of topics) topic.open = open;
              }, open);
              await expand(true);
              if (!reflow) {
                const scenario = route === '/' ? 'expanded support, selected quote' : 'expanded support, stale records, marketing opted out';
                await inspectAxe(page, label, supportManualReview, language, theme, scenario);
                supportScans++;
              }
              if (screenshot) {
                await mkdir(output, { recursive: true });
                const name = `${routeNames[route]}-support-${language}-${theme}-${width}.png`;
                await section.screenshot({ path: resolve(output, name), animations: 'disabled' });
              }
              await expand(false);
            }
            supportLayouts++;
            if (reflow) supportReflows++;
          }
        }
        const firstTopic = page.locator('#support details').first();
        await firstTopic.locator('summary').press('Enter');
        await change('theme', 'dark');
        assert.equal(await firstTopic.getAttribute('open'), '');
        await change('language', 'en');
        assert.equal(await page.locator('#support details[open]').count(), 0);
        await firstTopic.locator('summary').press('Space');
        assert.equal(await firstTopic.getAttribute('open'), '');
        await page.reload();
        await firstTopic.waitFor();
        assert.equal(await page.locator('#support details[open]').count(), 0);
      }
    }
    await page.close();
  }
  assert.deepEqual(errors, []);
  assert.equal(layouts, 81);
  assert.equal(notificationLayouts, 36);
  assert.equal(notificationReflows, 9);
  assert.equal(scans, 24);
  assert.equal(supportLayouts, 36);
  assert.equal(supportReflows, 18);
  assert.equal(supportScans, 18);
  assert.equal(leadContrast.length, 6);
  const weakestLeadContrast = Math.min(...leadContrast.map(sample => sample.ratio));
  if (output) await writeFile(resolve(output, 'lead-contrast.json'), JSON.stringify({ commit, samples: leadContrast }, null, 2) + '\n');
  console.log(JSON.stringify({
    commit, browser: browser.version(), layouts, notificationLayouts, notificationReflows, scans,
    supportLayouts, supportReflows, supportScans, violations: 0,
    manualReview: [...manualReview].sort(), supportManualReview: [...supportManualReview].sort(),
    axeEvidence: await axe.write(),
    leadContrast: { samples: leadContrast.length, weakest: weakestLeadContrast },
  }));
} finally {
  await browser.close();
  const closed = once(server, 'close');
  server.close();
  await closed;
}
