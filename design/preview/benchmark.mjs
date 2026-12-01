import { arch, cpus, platform, release } from 'node:os';
import { launchPinnedBrowser, report, revision, verifyCiHead } from './browser-tools.mjs';
import { previewUrl, startPreview } from './serve.mjs';

const source = process.env.BASELINE_TREE;
if (!source) throw new Error('Set BASELINE_TREE to the original PR #6 checkout');
const previousHead = '3240d34d746c1496e7a79b735bbe55eaffd3a149';
if (revision(source) !== previousHead) throw new Error(`Expected baseline ${previousHead}`);
const candidateHead = verifyCiHead();
const viewport = { width: 360, height: 800 };
const cpuSlowdown = 4;
const windowMs = 2500;
const panels = ['home', 'devices', 'bonuses', 'help'];

async function measure(browser, base, panel, motion) {
  const context = await browser.newContext({
    viewport, isMobile: true, hasTouch: true, deviceScaleFactor: 1,
    reducedMotion: motion === 'on' ? 'no-preference' : 'reduce',
  });
  try {
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpuSlowdown });
    await cdp.send('Performance.enable');
    await page.goto(base + '#' + panel);
    await page.locator('.geometry').waitFor();
    await page.waitForTimeout(500);
    const stats = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics
      .map(({ name, value }) => [name, value]));
    const start = await stats();
    await page.waitForTimeout(windowMs);
    const finish = await stats();
    const display = await page.evaluate(duration => new Promise(resolve => {
      const intervals = [];
      const longTasks = [];
      const observer = new PerformanceObserver(list => longTasks.push(...list.getEntries()));
      observer.observe({ type: 'longtask' });
      const until = performance.now() + duration;
      let previous;
      const frame = now => {
        if (previous !== undefined) intervals.push(now - previous);
        previous = now;
        if (now < until) {
          requestAnimationFrame(frame);
          return;
        }
        observer.disconnect();
        intervals.sort((a, b) => a - b);
        const loaded = [...performance.getEntriesByType('navigation'), ...performance.getEntriesByType('resource')];
        resolve({
          decodedBytes: loaded.reduce((sum, entry) => sum + entry.decodedBodySize, 0),
          frames: intervals.length,
          frameP95Ms: Number(intervals[Math.ceil(intervals.length * .95) - 1].toFixed(1)),
          over32msPct: Number((intervals.filter(ms => ms > 32).length / intervals.length * 100).toFixed(1)),
          longTasks: longTasks.length,
        });
      };
      requestAnimationFrame(frame);
    }), windowMs);
    return {
      panel, motion, ...display,
      idleTaskMs: Math.round((finish.TaskDuration - start.TaskDuration) * 1000),
      jsHeapMiB: Number((finish.JSHeapUsedSize / 2 ** 20).toFixed(2)),
    };
  } finally {
    await context.close();
  }
}

const browser = await launchPinnedBrowser();
const baseline = await startPreview({ port: 0, source });
const candidate = await startPreview({ port: 0 });
try {
  const rows = [];
  for (const panel of panels) {
    for (const motion of ['on', 'off']) {
      const before = await measure(browser, previewUrl(baseline), panel, motion);
      const after = await measure(browser, previewUrl(candidate), panel, motion);
      rows.push({ before, after });
    }
  }
  await report('benchmark.json', {
    previousHead, candidateHead, browser: browser.version(), node: process.version,
    environment: { platform: platform(), arch: arch(), kernel: release(), cpu: cpus()[0]?.model },
    viewport, cpuSlowdown, windowMs, rows,
  });
} finally {
  await browser.close();
  baseline.close();
  candidate.close();
}
