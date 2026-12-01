import { arch, cpus, platform, release } from 'node:os';
import { launchPinnedBrowser, report, revision, verifyCiHead } from './browser-tools.mjs';
import { previewUrl, startPreview } from './serve.mjs';

const source = process.env.BASELINE_TREE;
if (!source) throw new Error('Set BASELINE_TREE to the previous audited PR #6 checkout');
const previousHead = 'b0b38c2fb4bb31cb188f38ab1d09985c12ae3da4';
if (revision(source) !== previousHead) throw new Error(`Expected baseline ${previousHead}`);
const candidateHead = verifyCiHead();
const viewport = { width: 360, height: 800 };
const cpuSlowdown = 4;
const windowMs = 2500;
const rendererCpuWindowMs = 1500;
const panels = ['home', 'devices', 'bonuses', 'help'];

async function measure(browser, browserCdp, server, panel, motion, fallback = false) {
  const context = await browser.newContext({
    viewport, isMobile: true, hasTouch: true, deviceScaleFactor: 1,
    reducedMotion: motion === 'on' ? 'no-preference' : 'reduce',
  });
  let decodedBytes = 0;
  const countPayload = (request, response) => {
    response.once('finish', () => {
      if (request.method === 'GET' && response.statusCode === 200) {
        decodedBytes += Number(response.getHeader('Content-Length'));
      }
    });
  };
  server.on('request', countPayload);
  try {
    const page = await context.newPage();
    if (fallback) await page.addInitScript(() => { window.Worker = undefined; });
    const cdp = await context.newCDPSession(page);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpuSlowdown });
    await cdp.send('Performance.enable');
    await page.goto(previewUrl(server) + '#' + panel);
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
        resolve({
          frames: intervals.length,
          frameP95Ms: Number(intervals[Math.ceil(intervals.length * .95) - 1].toFixed(1)),
          over32msPct: Number((intervals.filter(ms => ms > 32).length / intervals.length * 100).toFixed(1)),
          longTasks: longTasks.length,
        });
      };
      requestAnimationFrame(frame);
    }), windowMs);
    // Chrome's artificial CPU slowdown itself consumes process CPU. Sample
    // actual renderer time (including workers) with slowdown disabled.
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 });
    await page.waitForTimeout(200);
    const rendererCpu = async () => new Map((await browserCdp.send('SystemInfo.getProcessInfo')).processInfo
      .filter(process => process.type === 'renderer')
      .map(process => [process.id, process.cpuTime]));
    const startCpu = await rendererCpu();
    await page.waitForTimeout(rendererCpuWindowMs);
    const finishCpu = await rendererCpu();
    const cpuSeconds = [...finishCpu].reduce((sum, [pid, cpu]) => sum + cpu - (startCpu.get(pid) || 0), 0);
    if (!finishCpu.size || !Number.isFinite(decodedBytes) || decodedBytes <= 0) {
      throw new Error('Benchmark did not capture renderer CPU or payload bytes');
    }
    return {
      panel, motion, decodedBytes, ...display,
      idleTaskMs: Math.round((finish.TaskDuration - start.TaskDuration) * 1000),
      rendererCpuMs: Math.round(cpuSeconds * 1000),
      jsHeapMiB: Number((finish.JSHeapUsedSize / 2 ** 20).toFixed(2)),
    };
  } finally {
    await context.close();
    server.off('request', countPayload);
  }
}

const browser = await launchPinnedBrowser();
const browserCdp = await browser.newBrowserCDPSession();
const baseline = await startPreview({ port: 0, source });
const candidate = await startPreview({ port: 0 });
try {
  const rows = [];
  for (const motion of ['on', 'off']) {
    const before = await measure(browser, browserCdp, baseline, 'home', motion);
    const after = await measure(browser, browserCdp, candidate, 'home', motion);
    rows.push({ before, after });
  }
  const fallback = [];
  for (const panel of panels) {
    const before = await measure(browser, browserCdp, baseline, panel, 'on', true);
    const after = await measure(browser, browserCdp, candidate, panel, 'on', true);
    fallback.push({ before, after });
  }
  await report('benchmark.json', {
    previousHead, candidateHead, browser: browser.version(), node: process.version,
    environment: { platform: platform(), arch: arch(), kernel: release(), cpu: cpus()[0]?.model },
    viewport, cpuSlowdown, windowMs, rendererCpuWindowMs, rows, fallback,
  });
} finally {
  await browser.close();
  baseline.close();
  candidate.close();
}
