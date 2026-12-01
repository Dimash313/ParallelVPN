import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { demo, createDemoSession } from './demo.mjs';
import { languages, messageKeys, translate, formatDate, formatNumber } from './locale.mjs';

for (const lang of Object.keys(languages)) {
  assert.deepEqual(messageKeys(lang), messageKeys('en'));
  for (const key of messageKeys(lang)) assert.ok(translate(lang, key).trim(), key);
  assert.ok(formatDate(lang, demo.until, true));
  assert.ok(formatNumber(lang, demo.used));
}
assert.equal(translate('unknown', 'home'), translate('en', 'home'));

const session = createDemoSession();
assert.equal(session.devices.length, 2);
assert.equal(session.add('unknown'), false);
for (let i = 0; i < 3; i++) assert.equal(session.add('tablet'), true);
assert.equal(session.available, 0);
assert.equal(session.add('tablet'), false);
assert.equal(new Set(session.devices.map(device => device.id)).size, demo.capacity);
for (const { id } of session.devices) {
  assert.equal(session.remove(id), true);
  assert.equal(session.remove(id), false);
}
assert.equal(session.available, demo.capacity);
assert.equal(session.apply('INVALID'), 'promoInvalid');
assert.equal(session.allowance, demo.total);
assert.equal(session.apply(' demo50 '), 'promoSuccess');
assert.equal(session.apply('DEMO50'), 'promoUsed');
assert.equal(session.allowance, demo.total + demo.bonus);
assert.equal(createDemoSession().allowance, demo.total);

const branding = new URL('../../packages/branding/', import.meta.url);
const checksums = readFileSync(new URL('SHA256SUMS', branding), 'utf8').trim().split('\n');
for (const line of checksums) {
  const [expected, file] = line.split('  ');
  const actual = createHash('sha256').update(readFileSync(new URL(file, branding))).digest('hex');
  assert.equal(actual, expected, file);
}
for (const folder of ['./', '../../packages/ui/', '../../packages/motion/']) {
  const directory = new URL(folder, import.meta.url);
  for (const file of readdirSync(directory).filter(name => name.endsWith('.mjs'))) {
    const result = spawnSync(process.execPath, ['--check', fileURLToPath(new URL(file, directory))], { stdio: 'inherit' });
    assert.equal(result.status, 0, file);
  }
}
console.log('PASS: locale parity and English fallback; demo limits, removal and promo idempotency; brand checksums; JavaScript syntax.');
