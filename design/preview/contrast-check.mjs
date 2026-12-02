import assert from 'node:assert/strict';
import { PNG } from 'pngjs';

const channels = Array.from({ length: 256 }, (_, value) => {
  const s = value / 255;
  return s <= .04045 ? s / 12.92 : ((s + .055) / 1.055) ** 2.4;
});
const luminance = ([r, g, b]) => channels[r] * .2126 + channels[g] * .7152 + channels[b] * .0722;
const probes = [
  { width: 1440, height: 900, locale: 'ru-RU' },
  { width: 390, height: 844, locale: 'en-GB' },
  { width: 390, height: 844, locale: 'ar-EG' },
  { width: 320, height: 740, locale: 'ru-RU', largeText: true },
];
const panels = ['home', 'devices', 'bonuses', 'help', 'subscription'];

async function textRanges(card) {
  return card.evaluate(element => {
    const copy = element.querySelector('.hero-copy, .sub-copy');
    const bounds = element.getBoundingClientRect();
    const walker = document.createTreeWalker(copy, NodeFilter.SHOW_TEXT);
    const result = [];
    const range = document.createRange();
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (!node.textContent.trim()) continue;
      const rgb = getComputedStyle(node.parentElement).color.match(/\d+/g).slice(0, 3).map(Number);
      range.selectNodeContents(node);
      for (const rect of range.getClientRects()) {
        if (rect.width < 1 || rect.height < 1) continue;
        result.push({
          rgb, label: node.textContent.trim(),
          x: rect.left - bounds.left, y: rect.top - bounds.top,
          right: rect.right - bounds.left, bottom: rect.bottom - bounds.top,
        });
      }
    }
    return result;
  });
}

function pixelContrast(png, regions) {
  let lowest = { ratio: Infinity };
  for (const rect of regions) {
    const foreground = luminance(rect.rgb);
    for (let y = Math.max(0, Math.ceil(rect.y)); y < Math.min(png.height, Math.floor(rect.bottom)); y++) {
      for (let x = Math.max(0, Math.ceil(rect.x)); x < Math.min(png.width, Math.floor(rect.right)); x++) {
        const i = (y * png.width + x) * 4;
        const background = luminance(png.data.subarray(i, i + 3));
        const ratio = (Math.max(foreground, background) + .05) / (Math.min(foreground, background) + .05);
        if (ratio < lowest.ratio) lowest = { ratio, label: rect.label, x, y, rgb: [...png.data.subarray(i, i + 3)] };
      }
    }
  }
  return lowest;
}

export async function measureArtContrast(browser, base) {
  let lowest = { ratio: Infinity };
  let backgrounds = 0;
  for (const probe of probes) {
    const context = await browser.newContext({
      viewport: { width: probe.width, height: probe.height }, locale: probe.locale,
      reducedMotion: 'reduce', isMobile: probe.width < 761, deviceScaleFactor: 1,
    });
    try {
      const page = await context.newPage();
      // Use the same rendering function directly in the Canvas 2D fallback to
      // sample deterministic phases while off, without a ticking worker.
      await page.addInitScript(() => { window.Worker = undefined; });
      await page.goto(base);
      await page.locator('h1').waitFor();
      if (probe.largeText) await page.addStyleTag({ content: ':root { font-size: 200% !important; }' });
      await page.addStyleTag({ content: `
        .rail { visibility: hidden; }
        .hide-ink :is(.hero-copy,.sub-copy), .hide-ink :is(.hero-copy,.sub-copy) * {
          color: transparent !important;
          text-decoration-color: transparent !important;
        }
      ` });
      for (const theme of ['dark', 'light']) {
        await page.locator('#top-theme').selectOption(theme);
        for (const panel of panels) {
          await page.evaluate(tab => { location.hash = tab; }, panel);
          const card = page.locator(`main[data-screen="${panel}"] :is(.hero,.sub-hero)`);
          await card.waitFor();
          await page.waitForFunction(() => !document.querySelector('main [aria-busy="true"]'));
          const canvas = card.locator('canvas');
          await canvas.evaluate(node => new Promise(resolve => {
            const ready = () => {
              if (Math.abs(node.getContext('2d').getTransform().a) < 1) resolve();
              else requestAnimationFrame(ready);
            };
            ready();
          }));
          const regions = await textRanges(card);
          assert.ok(regions.length);
          await card.evaluate(element => element.classList.add('hide-ink'));
          for (let frame = 0; frame < 6; frame++) {
            await canvas.evaluate(async (node, phase) => {
              const { createGeometry } = await import('/packages/motion/geometry.mjs');
              const ctx = node.getContext('2d');
              const width = parseFloat(getComputedStyle(node).width);
              const height = parseFloat(getComputedStyle(node).height);
              ctx.clearRect(0, 0, width, height);
              createGeometry(node.dataset.family, width, height, { fallback: true })(
                ctx, phase, document.documentElement.dataset.theme,
              );
            }, frame * Math.PI / 3);
            const screenshot = await card.screenshot({ scale: 'css', animations: 'disabled' });
            const pixels = PNG.sync.read(screenshot);
            const sample = pixelContrast(pixels, regions);
            assert.ok(Number.isFinite(sample.ratio));
            backgrounds++;
            if (sample.ratio < lowest.ratio) lowest = { ...sample, panel, theme, probe, frame };
          }
          await card.evaluate(element => element.classList.remove('hide-ink'));
        }
      }
    } finally {
      await context.close();
    }
  }
  assert.ok(lowest.ratio >= 4.5, `Text over artwork below 4.5:1: ${JSON.stringify(lowest)}`);
  return { backgrounds, weakest: { ...lowest, ratio: Number(lowest.ratio.toFixed(2)) } };
}
