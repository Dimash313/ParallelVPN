import assert from 'node:assert/strict';
import { mkdir, stat } from 'node:fs/promises';
import { resolve } from 'node:path';
import { loopMs } from '../../packages/motion/geometry.mjs';
import { artifactDirectory, launchPinnedBrowser, verifyCiHead } from './browser-tools.mjs';
import { previewUrl, startPreview } from './serve.mjs';

verifyCiHead();
const captures = [
  { name: 'flow', tab: 'home', locale: 'ru-RU', theme: 'dark' },
  { name: 'core', tab: 'devices', locale: 'ar-EG', theme: 'dark' },
  { name: 'mesh', tab: 'help', locale: 'en-GB', theme: 'light' },
  { name: 'particles', tab: 'bonuses', locale: 'en-GB', theme: 'dark' },
  { name: 'pulse', tab: 'bonuses', locale: 'en-GB', theme: 'dark' },
];
const viewport = { width: 960, height: 760 };
const browser = await launchPinnedBrowser();
const server = await startPreview({ port: 0 });
try {
  await mkdir(artifactDirectory, { recursive: true });
  for (const { name, tab, locale, theme } of captures) {
    const context = await browser.newContext({
      viewport, locale, reducedMotion: 'no-preference',
      recordVideo: { dir: artifactDirectory, size: viewport },
    });
    const page = await context.newPage();
    const video = page.video();
    try {
      await page.addInitScript(value => {
        localStorage.setItem('parallelvpn-preview.preferences', JSON.stringify({ theme: value, motion: true }));
      }, theme);
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.goto(previewUrl(server) + '#' + tab);
      await page.locator('.geometry').waitFor();
      if (name === 'pulse') {
        await page.waitForTimeout(650);
        await page.locator('#promo').fill('DEMO50');
        await page.locator('#promo').press('Enter');
        assert.equal(await page.locator('.pulse-light').evaluate(node => getComputedStyle(node).animationName), 'pulse');
        await page.waitForTimeout(1250);
      } else {
        await page.waitForTimeout(loopMs + 300);
      }
      assert.deepEqual(errors, []);
    } finally {
      await context.close();
    }
    const file = resolve(artifactDirectory, name + '.webm');
    await video.saveAs(file);
    await video.delete();
    assert.ok((await stat(file)).size > 1024);
    console.log(`Captured ${file}`);
  }
} finally {
  await browser.close();
  server.close();
}
