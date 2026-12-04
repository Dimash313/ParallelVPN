import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const chromiumVersion = '151.0.7922.34';
export const artifactDirectory = process.env.EVIDENCE_DIR || fileURLToPath(new URL('evidence/', import.meta.url));
const repository = fileURLToPath(new URL('../../', import.meta.url));

export async function launchPinnedBrowser() {
  const { chromium } = await import('playwright');
  const browser = await chromium.launch();
  if (browser.version() !== chromiumVersion) {
    const actual = browser.version();
    await browser.close();
    throw new Error(`Expected Chromium ${chromiumVersion}; got ${actual}`);
  }
  return browser;
}

export function revision(directory = repository) {
  return execFileSync('git', ['-C', directory, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
}

export function verifyCiHead() {
  const commit = revision();
  if (process.env.EXPECTED_HEAD) assert.equal(commit, process.env.EXPECTED_HEAD, 'CI must test the declared head');
  return commit;
}

export async function report(name, result) {
  const output = JSON.stringify(result, null, 2) + '\n';
  await mkdir(artifactDirectory, { recursive: true });
  await writeFile(resolve(artifactDirectory, name), output);
  console.log(output.trim());
}

async function scanAxeDocument(tags) {
  const result = await window.axe.run({ runOnly: { type: 'tag', values: tags } });
  const rgb = /^(?:#[0-9a-f]{6}|rgba?\([\d., %]+\))$/i;
  const color = value => rgb.test(value) ? value : null;

  function contrastEvidence(element, checks) {
    const check = checks.find(item => item.id === 'color-contrast');
    const { fgColor, bgColor, contrastRatio, expectedContrastRatio } = check?.data ?? {};
    const style = element && getComputedStyle(element);
    const backgroundLayers = [];
    for (let layer = element; layer; layer = layer.parentElement) {
      const paint = getComputedStyle(layer);
      const hasImage = paint.backgroundImage !== 'none';
      const hasCompositing = paint.opacity !== '1' || paint.filter !== 'none' ||
        paint.backdropFilter !== 'none' || paint.mixBlendMode !== 'normal';
      if (hasImage || hasCompositing || paint.backgroundColor !== 'rgba(0, 0, 0, 0)') {
        backgroundLayers.push({ element: layer.localName, color: color(paint.backgroundColor), hasImage, hasCompositing });
      }
    }
    const measured = color(fgColor) && color(bgColor) && Number.isFinite(contrastRatio) && contrastRatio > 1;
    return {
      computedForeground: style ? color(style.color) : null,
      fontSize: style?.fontSize ?? null,
      fontWeight: style?.fontWeight ?? null,
      backgroundLayers,
      axeMeasurement: measured ? { foreground: fgColor, background: bgColor, ratio: contrastRatio } : null,
      expected: /^[\d.]+:1$/.test(expectedContrastRatio) ? expectedContrastRatio : null,
    };
  }

  function finding(rule, node) {
    let element = null;
    if (node.target.length === 1 && typeof node.target[0] === 'string') {
      try { element = document.querySelector(node.target[0]); }
      catch { /* Keep axe's target when it does not resolve as a document selector. */ }
    }
    const checks = [...node.any, ...node.all, ...node.none];
    const evidence = {
      rule: rule.id, target: node.target, element: element?.localName ?? null,
      reason: rule.description,
      checks: checks.map(check => ({
        id: check.id,
        reasonCode: typeof check.data?.messageKey === 'string' ? check.data.messageKey : null,
        relatedTargets: check.relatedNodes.map(related => related.target),
      })),
    };
    if (rule.id === 'color-contrast') evidence.contrast = contrastEvidence(element, checks);
    if (rule.id === 'aria-prohibited-attr') {
      const data = checks.find(check => check.id === 'aria-prohibited-attr')?.data;
      evidence.aria = {
        axeRole: data?.role ?? null,
        explicitRole: element?.getAttribute('role') ?? null,
        prohibitedAttributes: (data?.prohibited ?? []).filter(attr => /^aria-[a-z]+$/.test(attr)),
      };
    }
    return evidence;
  }

  return {
    axeVersion: result.testEngine.version,
    route: location.pathname,
    renderedTheme: document.documentElement.dataset.theme,
    incomplete: result.incomplete.flatMap(rule => rule.nodes.map(node => finding(rule, node))),
    violations: result.violations.flatMap(rule => rule.nodes.map(node => finding(rule, node))),
  };
}

export function createAxeEvidence({ surface, commit, browser, tags, directory }) {
  const scans = [];
  let axeVersion;
  async function write() {
    const summary = {
      scans: scans.length,
      incompleteNodes: scans.reduce((count, scan) => count + scan.incomplete.length, 0),
      violationNodes: scans.reduce((count, scan) => count + scan.violations.length, 0),
    };
    if (directory) {
      await mkdir(directory, { recursive: true });
      const evidence = { commit, surface, browser, axeVersion, tags, summary, scans };
      await writeFile(resolve(directory, 'axe-node-evidence.json'), JSON.stringify(evidence, null, 2) + '\n');
    }
    return summary;
  }
  return {
    async scan(page, context) {
      const { axeVersion: version, ...finding } = await page.evaluate(scanAxeDocument, tags);
      axeVersion ??= version;
      assert.equal(version, axeVersion);
      const scan = { ...context, viewport: page.viewportSize(), ...finding };
      scans.push(scan);
      if (scan.violations.length) await write();
      return scan;
    },
    write,
  };
}
