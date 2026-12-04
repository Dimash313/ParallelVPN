import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdir } from 'node:fs/promises';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { createAxeEvidence, launchPinnedBrowser, verifyCiHead } from '../../design/preview/browser-tools.mjs';
import { label } from './copy.mjs';
import { startAdminPreview } from './serve.mjs';

const require = createRequire(new URL('../../design/preview/browser-tools.mjs', import.meta.url));
const browser = await launchPinnedBrowser();
const server = await startAdminPreview({ port: 0 });
const origin = `http://127.0.0.1:${server.address().port}`;
const commit = verifyCiHead();
const folder = process.env.EVIDENCE_DIR;
const axe = createAxeEvidence({
  surface: 'admin', commit, browser: browser.version(), directory: folder,
  tags: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'],
});
const errors = [];
let layouts = 0;
let scans = 0;
let audienceChecks = 0;
let healthLayouts = 0;
let healthReflows = 0;
let healthScans = 0;
const manualReview = new Set();
const healthManualReview = new Set();
const healthExamples = {
  normal: ['available', 'current', '2026-12-01T10:14:00Z', null],
  degraded: ['degraded', 'current', '2026-12-01T10:12:00Z', null],
  unavailable: ['unavailable', 'current', '2026-12-01T10:13:00Z', null],
  stale: ['unknown', 'stale', '2026-12-01T09:30:00Z', 'available'],
  unknown: ['unknown', 'unknown', null, null],
  recovery: ['recovered', 'current', '2026-12-01T10:15:00Z', null],
};
const healthChoices = Object.keys(healthExamples);
const policyLanguage = {
  ru: [/из будущих рекламных рассылок будут исключены получатели, отказавшиеся от них/i, /утверждения политики согласия и критериев отбора/],
  en: [/future marketing notifications will exclude recipients who have opted out/i, /approval of the consent and eligibility policy/],
  ar: [/ستستبعد الإشعارات التسويقية المستقبلية المستلمين الذين اختاروا إلغاء الاشتراك/, /اعتماد سياسة الموافقة والأهلية/],
};

async function setup(width) {
  const page = await browser.newPage({ viewport: { width, height: width >= 1200 ? 1100 : 920 }, reducedMotion: 'reduce' });
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('request', request => {
    if (new URL(request.url()).origin !== origin || ['fetch', 'xhr'].includes(request.resourceType())) errors.push(request.url());
  });
  await page.addInitScript({ path: require.resolve('axe-core/axe.min.js') });
  await page.goto(origin);
  await page.locator('h1').waitFor();
  return page;
}

const choose = (page, name, value) => page.locator(`select[name="${name}"]`).selectOption(value);
const settle = page => page.waitForFunction(() => !document.querySelector('[aria-busy="true"]'));
async function section(page, name) {
  await page.locator(`.admin-nav a[href="#${name}"]`).click();
  await page.locator(`nav a[href="#${name}"][aria-current="page"]`).waitFor();
  await settle(page);
}

async function capture(page, name) {
  if (!folder) return;
  await mkdir(folder, { recursive: true });
  await page.evaluate(() => {
    document.activeElement?.blur();
    scrollTo(0, 0);
  });
  await page.screenshot({ path: resolve(folder, name + '.png'), animations: 'disabled', fullPage: true });
}

async function scan(page, description, screen, scenario = 'default') {
  const locale = await page.locator('html').getAttribute('lang');
  const theme = await page.locator('#theme').inputValue();
  const role = await page.locator('#role').inputValue();
  const { violations, incomplete } = await axe.scan(page, { locale, theme, screen, role, scenario });
  assert.deepEqual(violations, [], description);
  for (const node of incomplete) {
    manualReview.add(node.rule);
    if (screen === 'health') healthManualReview.add(node.rule);
  }
  scans++;
  if (screen === 'health') healthScans++;
}

const localizedHealth = (language, prefix, value) => label(
  language, prefix + value[0].toUpperCase() + value.slice(1),
);
const healthSelect = page => page.locator('select[name="healthScenario"]');
async function assertHealth(page, language, scenario) {
  const [state, freshness, at, lastState] = healthExamples[scenario];
  const { timeText, ...facts } = await page.locator('main').evaluate(main => {
    const observation = main.querySelector('#health-observation');
    const state = observation.querySelector('[data-health-state]');
    const freshness = observation.querySelector('[data-health-freshness]');
    const provider = main.querySelector('[data-health-provider]');
    const field = main.querySelector('select');
    const time = observation.querySelector('time');
    return {
      choice: field.value,
      choices: [...field.options].map(option => option.value),
      describedBy: field.getAttribute('aria-describedby'),
      state: state.dataset.healthState,
      stateText: state.textContent,
      freshness: freshness.dataset.healthFreshness,
      freshnessText: freshness.textContent,
      at: time?.dateTime ?? null,
      timeText: time?.textContent ?? null,
      lastState: observation.querySelector('[data-health-last-state]')?.dataset.healthLastState ?? null,
      provider: provider.dataset.healthProvider,
      providerText: provider.textContent,
      atomic: observation.getAttribute('aria-atomic'),
      role: observation.getAttribute('role'),
      extraActions: main.querySelectorAll('a, button, form, input, [data-resource]').length,
      fits: document.documentElement.scrollWidth <= innerWidth + 1,
    };
  });
  assert.equal(await page.getByRole('combobox', { name: label(language, 'healthScenario'), exact: true }).count(), 1);
  assert.deepEqual(facts, {
    choice: scenario, choices: healthChoices, describedBy: 'health-note',
    state, stateText: localizedHealth(language, 'healthState', state),
    freshness, freshnessText: localizedHealth(language, 'healthFresh', freshness),
    at, lastState,
    provider: 'unknown', providerText: label(language, 'healthStateUnknown'),
    atomic: 'true', role: 'status', extraActions: 0, fits: true,
  }, `${language} ${scenario}`);
  if (at) {
    assert.match(timeText, /UTC$/);
    if (language === 'ar') assert.match(timeText, /[٠-٩]/);
  } else assert.equal(timeText, null);
}

async function checkHealthRoles(page) {
  const scopes = {
    admin: ['overview', 'accounts', 'catalog', 'promotions', 'audit', 'health'],
    support: ['overview', 'support', 'health'],
    billing: ['overview', 'payments', 'health'],
    reviewer: ['overview', 'audit', 'health'],
  };
  await page.evaluate(() => {
    window.previewStorageWrites = 0;
    for (const method of ['setItem', 'removeItem', 'clear']) {
      const original = Storage.prototype[method];
      Storage.prototype[method] = function (...args) {
        window.previewStorageWrites++;
        return original.apply(this, args);
      };
    }
  });
  const storage = () => page.evaluate(() => ({
    local: { ...localStorage }, session: { ...sessionStorage }, cookies: document.cookie,
    writes: window.previewStorageWrites,
  }));
  const before = await storage();
  let selected = 'normal';
  let aggregate;
  for (const [role, sections] of Object.entries(scopes)) {
    await page.locator('#role').selectOption(role);
    const nav = await page.locator('.admin-nav a').evaluateAll(links => links.map(link => link.hash.slice(1)));
    assert.deepEqual(nav, sections);
    const denied = ['accounts', 'payments', 'promotions', 'support'].find(name => !sections.includes(name));
    await page.evaluate(name => { location.hash = name; }, denied);
    await page.getByText('This section is unavailable for this demo role.').waitFor();
    assert.equal(await healthSelect(page).count(), 0);
    await section(page, 'health');
    await assertHealth(page, 'en', selected);
    const requests = [];
    const record = request => requests.push(request.url());
    page.on('request', record);
    try {
      for (const choice of healthChoices) {
        await choose(page, 'healthScenario', choice);
        await assertHealth(page, 'en', choice);
        selected = choice;
      }
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      assert.deepEqual(requests, [], role);
    } finally { page.off('request', record); }
    const content = await page.locator('main').textContent();
    aggregate ??= content;
    assert.equal(content, aggregate, role);
  }
  assert.deepEqual(await storage(), before, 'health must leave storage and cookies untouched');

  await page.locator('#role').selectOption('admin');
  await section(page, 'accounts');
  assert.equal(await page.locator('[name="scenario"]').inputValue(), 'stale');
  assert.equal(await page.getByRole('meter').getAttribute('aria-valuenow'), '24');
  await section(page, 'catalog');
  assert.equal(await page.locator('[name="days"]:checked').inputValue(), '360');
  assert.equal(await page.locator('[name="devices"]:checked').inputValue(), '10');
  assert.equal(await page.locator('[name="price"]').inputValue(), 'inReview');
  await section(page, 'promotions');
  assert.equal(await page.locator('[name="state"]').inputValue(), 'paused');
  await section(page, 'audit');
  assert.equal(await page.getByText('Campaign draft saved').count(), 2);
  assert.equal(await page.getByText('Subscription settings saved').count(), 1);
  return Object.keys(scopes).length;
}

async function checkHealthInteraction(page) {
  await section(page, 'health');
  await assertHealth(page, 'en', 'normal');
  await healthSelect(page).press('ArrowDown');
  await assertHealth(page, 'en', 'degraded');
  assert.equal(await page.locator(':focus').getAttribute('name'), 'healthScenario');
  await healthSelect(page).evaluate(field => {
    const invalid = new Option('Invalid choice', '__proto__');
    field.add(invalid);
    field.value = invalid.value;
    field.dispatchEvent(new Event('change', { bubbles: true }));
    invalid.remove();
  });
  await assertHealth(page, 'en', 'degraded');
  await section(page, 'overview');
  await section(page, 'health');
  await assertHealth(page, 'en', 'degraded');
  await page.locator('#language').selectOption('ar');
  await page.locator('html[dir="rtl"]').waitFor();
  await page.locator('#theme').selectOption('auto');
  for (const theme of ['light', 'dark']) {
    await page.emulateMedia({ colorScheme: theme });
    await page.locator(`html[data-theme="${theme}"]`).waitFor();
    await assertHealth(page, 'ar', 'degraded');
  }
  await page.getByRole('button', { name: label('ar', 'reset') }).click();
  await assertHealth(page, 'ar', 'normal');
  await choose(page, 'healthScenario', 'recovery');
  await page.reload();
  await assertHealth(page, 'ar', 'normal');
  assert.equal(await page.locator('#theme').inputValue(), 'auto');
  assert.equal(await page.locator('#language').inputValue(), 'ar');
  await page.locator('#language').selectOption('en');
}

try {
  assert.equal((await fetch(origin + '/AGENTS.md')).status, 404);
  assert.equal((await fetch(origin, { method: 'POST' })).status, 404);
  assert.match((await fetch(origin)).headers.get('content-security-policy'), /connect-src 'none'/);

  for (const width of [1440, 390, 320]) {
    const page = await setup(width);
    for (const language of ['ru', 'en', 'ar']) {
      await page.locator('#language').selectOption(language);
      for (const theme of ['dark', 'light']) {
        await page.locator('#theme').selectOption(theme);
        for (const name of ['overview', 'accounts', 'catalog', 'promotions', 'audit', 'health']) {
          await section(page, name);
          const description = `${name} ${language} ${theme} @ ${width}`;
          assert.equal(await page.locator('html').getAttribute('lang'), language);
          assert.equal(await page.locator('html').getAttribute('dir'), language === 'ar' ? 'rtl' : 'ltr');
          assert.equal(await page.locator('html').getAttribute('data-theme'), theme);
          assert.equal(await page.locator('html').getAttribute('data-motion'), 'off');
          assert.equal(await page.locator('h1').count(), 1, description);
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), description);
          assert.ok(await page.locator('a[href]').evaluateAll(links => links.every(link => link.origin === location.origin)));
          layouts++;
          if (width === 390 && name === 'promotions' && theme === 'dark') {
            const audience = page.locator('select[name="audience"]');
            const notice = page.locator('#marketing-policy');
            for (const value of ['all', 'eligible']) {
              await audience.selectOption(value);
              assert.equal(await audience.inputValue(), value);
              assert.ok(await notice.isVisible(), description);
              assert.equal(await audience.getAttribute('aria-describedby'), 'marketing-policy');
              const copy = await notice.textContent();
              for (const phrase of policyLanguage[language]) assert.match(copy, phrase, description);
              assert.equal(await page.locator('[data-preview="audience"]').textContent(),
                await audience.locator('option:checked').textContent(), description);
              audienceChecks++;
            }
          }
          if (name === 'promotions') {
            const preview = page.getByRole('group', { name: label(language, 'notification'), exact: true });
            assert.ok(await preview.locator('[data-preview="message"]').isVisible(), description);
          }
          if (width === 390 && ['overview', 'accounts', 'promotions'].includes(name)) await scan(page, description, name);
          if (width === 1440 && language === 'ru' && theme === 'dark' && name === 'overview') await capture(page, 'overview-ru-dark');
          if (width === 390 && language === 'ar' && theme === 'light' && name === 'accounts') await capture(page, 'accounts-ar-light');
          if (name === 'health') {
            for (const choice of healthChoices) {
              await choose(page, 'healthScenario', choice);
              await assertHealth(page, language, choice);
              healthLayouts++;
              if (width === 390) await scan(page, `${description} ${choice}`, name, choice);
              if (width === 1440 && language === 'en' && theme === 'dark' && choice === 'unavailable') {
                await capture(page, 'health-unavailable-en-dark');
              }
              if (width === 320 && language === 'ar' && theme === 'light' && choice === 'stale') {
                await capture(page, 'health-stale-ar-light');
              }
            }
            await choose(page, 'healthScenario', 'normal');
          }
        }
      }
    }

    if (width === 320) {
      await page.addStyleTag({ content: 'html { font-size: 200% !important }' });
      await section(page, 'promotions');
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    }
    if (width === 320 || width === 1440) {
      if (width === 1440) await page.addStyleTag({ content: 'html { font-size: 200% !important }' });
      await section(page, 'health');
      for (const language of ['ru', 'en', 'ar']) {
        await page.locator('#language').selectOption(language);
        for (const theme of ['light', 'dark']) {
          await page.locator('#theme').selectOption(theme);
          await choose(page, 'healthScenario', 'stale');
          await assertHealth(page, language, 'stale');
          healthReflows++;
        }
      }
    }
    await page.close();
  }

  const page = await setup(1440);
  await page.keyboard.press('Tab');
  assert.equal(await page.locator(':focus').getAttribute('href'), '#main');
  await page.keyboard.press('Enter');
  assert.equal(await page.locator(':focus').getAttribute('id'), 'main');
  await page.locator('#language').selectOption('en');
  await section(page, 'promotions');
  assert.equal(await page.locator('select[name="scope"]').inputValue(), 'global');
  await page.getByRole('button', { name: 'New campaign' }).click();
  assert.equal(await page.locator(':focus').getAttribute('name'), 'name');
  await page.locator('input[name="name"]').fill('Fixture winter campaign');
  await page.locator('input[name="discount"]').fill('18');
  for (const [scope, value] of [['term', '90'], ['slots', '10'], ['category', 'returningAccounts']]) {
    await choose(page, 'scope', scope);
    await choose(page, 'scopeValue', value);
  }
  await choose(page, 'scope', 'code');
  await page.locator('input[name="scopeValue"]').fill('WINTER-DEMO');
  await choose(page, 'state', 'scheduled');
  await page.getByRole('button', { name: 'Save draft' }).click();
  assert.match(await page.locator('.form-errors').textContent(), /End must be after start/);
  await page.locator('[name="start"]').fill('2026-12-10');
  await page.locator('[name="end"]').fill('2026-12-20');
  await choose(page, 'channel', 'telegram');
  await choose(page, 'audience', 'eligible');
  const message = page.locator('textarea[name="message"]');
  await message.fill('<strong>literal</strong>');
  assert.equal(await page.locator('[data-preview="message"]').textContent(), '<strong>literal</strong>');
  assert.equal(await page.locator('[data-preview="message"] strong').count(), 0);
  await page.locator('[name="subject"]').fill('Winter offer · demo');
  await message.fill('Synthetic notification preview for a fixture audience.');
  assert.equal(await page.locator('[data-preview="discount"]').textContent(), '18%');
  await page.getByRole('button', { name: 'Save draft' }).click();
  assert.equal(await page.locator('select[name="campaign"]').inputValue(), 'DEMO-PROMO-002');
  await capture(page, 'campaign-en-dark');
  await choose(page, 'state', 'paused');
  await page.getByRole('button', { name: 'Save draft' }).click();
  await section(page, 'audit');
  assert.equal(await page.getByText('Campaign draft saved').count(), 2);

  await section(page, 'catalog');
  await page.locator('[name="days"][value="360"]').check();
  await page.locator('[name="devices"][value="10"]').check();
  await choose(page, 'price', 'inReview');
  await page.getByRole('button', { name: 'Save draft' }).click();
  await page.locator('[name="devices"][value="1"]').check();
  assert.equal(await page.locator('[name="price"]').inputValue(), 'unconfigured');
  await page.locator('[name="devices"][value="10"]').check();
  assert.equal(await page.locator('[name="price"]').inputValue(), 'inReview');
  await section(page, 'accounts');
  await choose(page, 'scenario', 'unknown');
  await settle(page);
  assert.equal(await page.getByRole('meter').count(), 0);
  assert.equal(await page.locator('[data-state="unknown"]').count(), 3);
  await choose(page, 'scenario', 'stale');
  await settle(page);
  assert.equal(await page.getByRole('meter').getAttribute('aria-valuenow'), '24');
  assert.equal(await page.locator('[data-state="stale"]').count(), 3);

  const healthRoles = await checkHealthRoles(page);

  await page.locator('#role').selectOption('support');
  assert.equal(await page.locator('a[href="#accounts"]').count(), 0);
  await page.evaluate(() => { location.hash = 'promotions'; });
  await page.getByText('This section is unavailable for this demo role.').waitFor();
  assert.equal(await page.locator('#campaign-form').count(), 0);
  await section(page, 'support');
  await page.locator('summary').first().press('Enter');
  await page.getByText('DEMO-CASE-014').waitFor();
  await scan(page, 'support', 'support', 'expanded case');
  await page.locator('#role').selectOption('billing');
  await section(page, 'payments');
  assert.equal(await page.locator('.payment-list li').count(), 3);
  assert.equal(await page.locator('main button').count(), 0);
  await scan(page, 'payments', 'payments');
  await page.locator('#role').selectOption('reviewer');
  await section(page, 'audit');
  assert.equal(await page.locator('main button').count(), 0);
  await scan(page, 'audit', 'audit');

  await page.locator('#role').selectOption('admin');
  await section(page, 'promotions');
  assert.equal(await page.locator('[name="state"]').inputValue(), 'paused');
  await page.getByRole('button', { name: 'Reset demo session' }).click();
  assert.equal(await page.locator('[name="campaign"] option').count(), 2);
  await checkHealthInteraction(page);
  await page.locator('#theme').selectOption('auto');
  await page.emulateMedia({ colorScheme: 'light' });
  await page.locator('html[data-theme="light"]').waitFor();
  await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'no-preference' });
  await section(page, 'overview');
  await page.locator('html[data-theme="dark"][data-motion="on"]').waitFor();
  const pixels = () => {
    const canvas = new OffscreenCanvas(24, 24).getContext('2d');
    canvas.drawImage(document.querySelector('.geometry'), 0, 0, 24, 24);
    return canvas.getImageData(0, 0, 24, 24).data.join(',');
  };
  await page.waitForFunction(pixels);
  const first = await page.evaluate(pixels);
  await page.waitForFunction(({ source, first }) => {
    const canvas = new OffscreenCanvas(24, 24).getContext('2d');
    canvas.drawImage(document.querySelector(source), 0, 0, 24, 24);
    return canvas.getImageData(0, 0, 24, 24).data.join(',') !== first;
  }, { source: '.geometry', first });
  await page.reload();
  assert.equal(await page.locator('#theme').inputValue(), 'auto');
  assert.deepEqual(errors, []);
  assert.equal(audienceChecks, 6);
  console.log(JSON.stringify({
    commit, browser: browser.version(), layouts, audienceChecks, scans, violations: 0,
    healthLayouts, healthReflows, healthRoles, healthScans,
    manualReview: [...manualReview].sort(), healthManualReview: [...healthManualReview].sort(),
    axeEvidence: await axe.write(),
  }));
} finally {
  await browser.close();
  const closed = once(server, 'close');
  server.close();
  await closed;
}
