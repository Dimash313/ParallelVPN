import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdir } from 'node:fs/promises';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { launchPinnedBrowser, verifyCiHead } from '../../design/preview/browser-tools.mjs';
import { startWebPreview } from './serve.mjs';

const require = createRequire(new URL('../../design/preview/browser-tools.mjs', import.meta.url));
const commit = verifyCiHead();
const server = await startWebPreview({ port: 0 });
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await launchPinnedBrowser();
const errors = [];
const output = process.env.EVIDENCE_DIR;
let layouts = 0;
let scans = 0;
try {
  const denied = await fetch(base + '/AGENTS.md');
  assert.equal(denied.status, 404);
  assert.equal((await fetch(base + '/cabinet', { redirect: 'manual' })).headers.get('location'), '/cabinet/');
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
    async function inspect(route, language, theme) {
      await load();
      await page.locator('h1').waitFor();
      const label = `${route} ${language} ${theme} @ ${width}`;
      assert.equal(await page.locator('html').getAttribute('dir'), language === 'ar' ? 'rtl' : 'ltr', label);
      assert.equal(await page.locator('html').getAttribute('data-motion'), 'off', label);
      assert.equal(await page.locator('html').getAttribute('data-theme'), theme, label);
      assert.equal(await page.locator('h1').count(), 1, label);
      await page.waitForFunction(() => [...document.querySelectorAll('[data-brand]')].every(img => img.complete && img.naturalWidth > 0));
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), label);
      assert.ok(await page.locator('a[href]').evaluateAll(anchors => anchors.every(a => a.origin === location.origin)), label);
      layouts++;
      if (width === 390) {
        const violations = await page.evaluate(async () => (await window.axe.run({
          runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
        })).violations.map(rule => [rule.id, rule.nodes.map(node => node.target)]));
        assert.deepEqual(violations, [], label);
        scans++;
      }
    }
    for (const route of ['/', '/cabinet/']) {
      await page.goto(base + route);
      for (const language of ['ru', 'en', 'ar']) {
        await change('language', language);
        for (const theme of ['dark', 'light']) {
          await change('theme', theme);
          await inspect(route, language, theme);
          if (output && ((route === '/' && width === 1440 && language === 'ru' && theme === 'dark')
            || (route === '/cabinet/' && width === 1440 && language === 'en' && theme === 'dark')
            || (route === '/cabinet/' && width === 390 && language === 'ar' && theme === 'light'))) {
            await capture(`${route === '/' ? 'site' : 'cabinet'}-${language}-${theme}`);
          }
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
    }
    if (width === 320) {
      for (const route of ['/', '/cabinet/']) {
        if (route === '/') await page.locator('.routes a[href="/"]').click();
        else await page.locator('.routes a[href="/cabinet/"]').click();
        await page.addStyleTag({ content: 'html { font-size: 200% }' });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), route);
      }
    }
    await page.close();
  }
  assert.deepEqual(errors, []);
  console.log(JSON.stringify({ commit, browser: browser.version(), layouts, scans, violations: 0 }));
} finally {
  await browser.close();
  const closed = once(server, 'close');
  server.close();
  await closed;
}
