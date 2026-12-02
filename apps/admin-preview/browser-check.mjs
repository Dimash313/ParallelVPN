import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdir } from 'node:fs/promises';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { launchPinnedBrowser, verifyCiHead } from '../../design/preview/browser-tools.mjs';
import { startAdminPreview } from './serve.mjs';

const require = createRequire(new URL('../../design/preview/browser-tools.mjs', import.meta.url));
const browser = await launchPinnedBrowser();
const server = await startAdminPreview({ port: 0 });
const origin = `http://127.0.0.1:${server.address().port}`;
const commit = verifyCiHead();
const folder = process.env.EVIDENCE_DIR;
const errors = [];
let layouts = 0;
let scans = 0;
let audienceChecks = 0;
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

async function scan(page, description) {
  const violations = await page.evaluate(async () => (await window.axe.run({
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
  })).violations.map(rule => [rule.id, rule.nodes.map(node => node.target)]));
  assert.deepEqual(violations, [], description);
  scans++;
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
          if (width === 390 && ['overview', 'accounts', 'promotions'].includes(name)) await scan(page, description);
          if (width === 1440 && language === 'ru' && theme === 'dark' && name === 'overview') await capture(page, 'overview-ru-dark');
          if (width === 390 && language === 'ar' && theme === 'light' && name === 'accounts') await capture(page, 'accounts-ar-light');
        }
      }
    }

    if (width === 320) {
      await page.addStyleTag({ content: 'html { font-size: 200% !important }' });
      await section(page, 'promotions');
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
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

  await page.locator('#role').selectOption('support');
  assert.equal(await page.locator('a[href="#accounts"]').count(), 0);
  await page.evaluate(() => { location.hash = 'promotions'; });
  await page.getByText('This section is unavailable for this demo role.').waitFor();
  assert.equal(await page.locator('#campaign-form').count(), 0);
  await section(page, 'support');
  await page.locator('summary').first().press('Enter');
  await page.getByText('DEMO-CASE-014').waitFor();
  await scan(page, 'support');
  await page.locator('#role').selectOption('billing');
  await section(page, 'payments');
  assert.equal(await page.locator('.payment-list li').count(), 3);
  assert.equal(await page.locator('main button').count(), 0);
  await scan(page, 'payments');
  await page.locator('#role').selectOption('reviewer');
  await section(page, 'audit');
  assert.equal(await page.locator('main button').count(), 0);
  await scan(page, 'audit');

  await page.locator('#role').selectOption('admin');
  await section(page, 'promotions');
  assert.equal(await page.locator('[name="state"]').inputValue(), 'paused');
  await page.getByRole('button', { name: 'Reset demo session' }).click();
  assert.equal(await page.locator('[name="campaign"] option').count(), 2);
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
  console.log(JSON.stringify({ commit, browser: browser.version(), layouts, audienceChecks, scans, violations: 0 }));
} finally {
  await browser.close();
  const closed = once(server, 'close');
  server.close();
  await closed;
}
