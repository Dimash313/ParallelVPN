import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { demo, createDemoSession } from './demo.mjs';
import { languages, messageKeys, translate, formatDate, formatNumber } from './locale.mjs';
import { createGeometry, loopMs } from '../../packages/motion/geometry.mjs';
import { createFixtureSource, createResourceReader, deviceOptions, lifecycle, quoteForSelection, subscriptionTerms } from './data.mjs';

if (process.env.GITHUB_ACTIONS === 'true' && process.env.EXPECTED_HEAD) {
  const baseline = 'b0b38c2fb4bb31cb188f38ab1d09985c12ae3da4';
  const hasBaseline = () => spawnSync('git', ['cat-file', '-e', baseline + '^{commit}'], { stdio: 'ignore' }).status === 0;
  if (!hasBaseline()) {
    // The visual PR was squash-merged and its branch was deleted. Its public
    // pull ref still reaches the pinned benchmark commit used by Visual CI.
    const fetchBaseline = spawnSync('git', [
      'fetch', '--no-tags', 'https://github.com/Dimash313/ParallelVPN.git', 'refs/pull/6/head',
    ], { stdio: 'inherit' });
    assert.equal(fetchBaseline.status, 0, 'Fetch the archived visual benchmark history');
    assert.ok(hasBaseline(), 'Find the exact pinned visual benchmark commit');
  }
}

assert.ok(loopMs >= 12_000 && loopMs <= 20_000);
function verifyGeometry(family, fallback) {
  const draw = createGeometry(family, 390, 280, { fallback });
  const vertices = phase => {
    const points = [];
    const record = (x, y) => points.push([x, y]);
    draw({ beginPath() {}, stroke() {}, fill() {}, moveTo: record, lineTo: record, arc: record }, phase, 'dark');
    return points;
  };
  const initial = vertices(0);
  const halfway = vertices(Math.PI * .6);
  const seam = vertices(2 * Math.PI);
  assert.ok(initial.length > 100, family);
  assert.equal(initial.length, halfway.length, family);
  assert.equal(initial.length, seam.length, family);
  const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  assert.ok(initial.every((p, index) => distance(p, seam[index]) < .001), family + ' loop seam');
  // A changing pairwise distance rules out translating, or rigidly rotating,
  // an unchanged planar drawing.
  const distances = points => points.map((point, index) => distance(point, points[(index + 57) % points.length]));
  const changed = distances(halfway);
  const ratios = distances(initial).flatMap((value, i) => value > .1 ? [changed[i] / value] : []);
  assert.ok(Math.max(...ratios) - Math.min(...ratios) > .05, family + ' internal movement');
}

for (const family of ['flow', 'core', 'mesh', 'particles']) {
  verifyGeometry(family, false);
  verifyGeometry(family, true);
}

assert.equal(new URL(demo.referralUrl).hostname, 'example.invalid');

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

const adapter = createFixtureSource({ delay: 0 });
const live = new AbortController();
const read = (resource, scenario, retry = false) => adapter.read(resource, { scenario, retry, signal: live.signal });
for (const status of lifecycle) {
  assert.equal((await read('subscription', status)).value.status, status);
}
assert.equal((await read('traffic', 'zero')).value.used, 0);
assert.deepEqual(await read('traffic', 'unknown'), { state: 'unknown' });
assert.equal((await read('traffic', 'stale')).state, 'stale');
assert.equal((await read('subscription', 'unavailable')).state, 'unavailable');
assert.equal((await read('devices', 'empty')).value.items.length, 0);
await assert.rejects(read('traffic', 'retry'));
assert.equal((await read('traffic', 'retry', true)).state, 'ready');
assert.equal(await adapter.mutate('promo', 'DEMO50', { signal: live.signal }), 'promoSuccess');
assert.equal((await read('traffic', 'default')).value.limit, 170);
const options = { signal: live.signal, selection: { days: 30, devices: 1 } };
const defaultQuote = await adapter.read('quote', options);
assert.deepEqual(defaultQuote.value, { selection: options.selection, price: null, trafficGb: null });
assert.equal((await adapter.read('quote', { ...options, scenario: 'quoteSample' })).value.sample, true);
for (const days of subscriptionTerms) {
  for (const devices of deviceOptions) {
    const selection = { days, devices };
    const result = await adapter.read('quote', { ...options, selection });
    assert.deepEqual(result.value.selection, selection);
    assert.equal(result.value.trafficGb, null);
  }
}
for (const selection of [{ days: 31, devices: 1 }, { days: 30, devices: 0 }, { days: 30, devices: 11 }]) {
  await assert.rejects(adapter.read('quote', { ...options, selection }), RangeError);
}
assert.deepEqual(quoteForSelection(defaultQuote, { days: 90, devices: 1 }), { state: 'staleQuote' });
const stale = await adapter.read('quote', { ...options, scenario: 'stale' });
assert.deepEqual(quoteForSelection(stale, options.selection), { state: 'staleQuote' });

const canceledRead = read('devices', 'default');
live.abort();
await assert.rejects(canceledRead, { name: 'AbortError' });

const pending = [];
const visible = [];
const reader = createResourceReader({
  read: (_, options) => new Promise(resolve => pending.push({ resolve, signal: options.signal })),
}, (key, result) => visible.push([key, result]));
const old = reader.load(['traffic'], { scenario: 'default' });
await Promise.resolve();
const newer = reader.load(['traffic'], { scenario: 'zero' });
await Promise.resolve();
assert.equal(pending[0].signal.aborted, true);
const zeroTraffic = await adapter.read('traffic', { scenario: 'zero', signal: new AbortController().signal });
pending[1].resolve(zeroTraffic);
await newer;
pending[0].resolve({ state: 'ready', value: { used: 36.8 } });
await old;
const departed = reader.load(['devices'], { scenario: 'default' });
await Promise.resolve();
reader.cancel();
pending[2].resolve({ state: 'ready', value: { items: [] } });
await departed;
assert.deepEqual(visible, [['traffic', zeroTraffic]]);

const olderQuote = reader.load(['quote'], { selection: { days: 30, devices: 1 } });
await Promise.resolve();
const latestQuote = reader.load(['quote'], { selection: { days: 360, devices: 10 } });
await Promise.resolve();
pending[4].resolve({ state: 'ready', value: { selection: { days: 360, devices: 10 }, price: null, trafficGb: null } });
await latestQuote;
pending[3].resolve({ state: 'ready', value: defaultQuote.value });
await olderQuote;
assert.equal(pending[3].signal.aborted, true);
assert.equal(visible.filter(([key]) => key === 'quote').length, 1);
assert.deepEqual(visible.at(-1)[1].value.selection, { days: 360, devices: 10 });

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
console.log('PASS: locale parity, demo lifecycle, async fixture states, cancellation and out-of-order reads, brand checksums, motion and syntax.');
