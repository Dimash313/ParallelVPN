import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

export const chromiumVersion = '151.0.7922.34';
export const artifactDirectory = process.env.EVIDENCE_DIR || fileURLToPath(new URL('evidence/', import.meta.url));
const repository = fileURLToPath(new URL('../../', import.meta.url));

export async function launchPinnedBrowser() {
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
