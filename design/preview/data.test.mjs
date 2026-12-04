import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { runInNewContext } from 'node:vm';

import { createAxeEvidence } from './browser-tools.mjs';
import { createFixtureSource, createResourceReader, deviceOptions, lifecycle, subscriptionTerms } from './data.mjs';
import { createDemoNotificationPreference } from './demo.mjs';
import { formatDate, formatMoney, formatNumber, helpTopics, languages, messageKeys, translate } from './locale.mjs';
import { createRecords } from './records.mjs';

const selection = { days: 30, devices: 1 };
const otherSelection = { days: 360, devices: 10 };
const historicalDate = '2026-11-30';
const snapshotDate = '2026-11-28';
const subscription = { status: 'active', name: 'ParallelVPN', startedAt: snapshotDate, until: '2026-12-28' };
const traffic = { used: 36.8, limit: 120, remaining: 83.2, sampledAt: snapshotDate };
const device = { id: 1, kind: 'mobile', date: snapshotDate };
const devices = { items: [device], capacity: 2, available: 1 };
const payment = { id: 'DEMO-PAY-006', date: snapshotDate, status: 'paymentCompleted' };
const quote = { selection, price: null, trafficGb: null };
const error = { state: 'error' };
const ready = value => ({ state: 'ready', value });
const stale = value => ({ state: 'stale', value, asOf: historicalDate });

test('axe evidence records findings by scenario and keeps indeterminate contrast separate from measurements', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'parallel-axe-'));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const tags = ['wcag2aa'];
  const evidence = createAxeEvidence({ surface: 'web', commit: 'fixture', browser: 'fixture', directory, tags });
  const rule = (id, selector, data) => ({
    id, description: 'Public axe rule description',
    nodes: [{ target: [selector], html: '<p>private text</p>', failureSummary: 'private text',
      any: [{ id, data, relatedNodes: [{ target: ['.panel'], html: 'private text' }] }], all: [], none: [] }],
  });
  const incomplete = rule('color-contrast', '.intro', { messageKey: 'bgGradient', contrastRatio: 0 });
  const violation = rule('color-contrast', '.small', { fgColor: '#333333', bgColor: '#444444', contrastRatio: 1.29 });
  const card = { localName: 'section' };
  const paragraph = { localName: 'p', parentElement: card };
  const browser = {
    window: { axe: { run: options => {
      assert.deepEqual(structuredClone(options), { runOnly: { type: 'tag', values: tags } });
      return { testEngine: { version: 'fixture' }, incomplete: [incomplete], violations: [violation] };
    } } },
    location: { pathname: '/cabinet/', search: '?private text' },
    document: { documentElement: { dataset: { theme: 'light' } }, querySelector: () => paragraph },
    getComputedStyle: element => ({ color: 'rgb(51, 51, 51)', fontSize: '16px', fontWeight: '400',
      backgroundColor: 'rgba(0, 0, 0, 0)', backgroundImage: element === card ? 'url(private text)' : 'none',
      opacity: '1', filter: 'none', backdropFilter: 'none', mixBlendMode: 'normal' }),
  };
  const page = {
    viewportSize: () => ({ width: 390, height: 900 }),
    evaluate: async (fn, args) => structuredClone(await runInNewContext('(' + fn + ')(tags)', { ...browser, tags: args })),
  };
  const scan = await evidence.scan(page, { locale: 'ar', theme: 'auto', scenario: 'expanded support' });
  assert.equal(scan.incomplete[0].contrast.axeMeasurement, null);
  assert.deepEqual(scan.incomplete[0].checks, [{ id: 'color-contrast', reasonCode: 'bgGradient', relatedTargets: [['.panel']] }]);
  assert.deepEqual(scan.violations[0].contrast.axeMeasurement, { foreground: '#333333', background: '#444444', ratio: 1.29 });
  assert.deepEqual(scan.incomplete[0].contrast.backgroundLayers, [{ element: 'section', color: 'rgba(0, 0, 0, 0)', hasImage: true, hasCompositing: false }]);
  const path = join(directory, 'axe-node-evidence.json');
  const saved = await readFile(path, 'utf8');
  assert.doesNotMatch(saved, /private text/);
  const summary = await evidence.write();
  assert.equal(await readFile(path, 'utf8'), saved);
  assert.deepEqual(summary, { scans: 1, incompleteNodes: 1, violationNodes: 1 });
  assert.deepEqual(JSON.parse(saved), { commit: 'fixture', surface: 'web', browser: 'fixture', axeVersion: 'fixture', tags,
    summary, scans: [scan] });
  assert.deepEqual([scan.route, scan.locale, scan.theme, scan.renderedTheme, scan.scenario, scan.viewport],
    ['/cabinet/', 'ar', 'auto', 'light', 'expanded support', { width: 390, height: 900 }]);
});

async function read(resource, source, context = { selection }) {
  const published = [];
  const reader = createResourceReader(source, (key, result) => published.push([key, result]));
  await reader.load([resource], context);
  assert.equal(published.length, 1);
  assert.equal(published[0][0], resource);
  return published[0][1];
}

const valueFrom = (resource, incoming, context) => read(resource, { read: () => incoming }, context);

function records(language) {
  return createRecords(
    (key, values) => translate(language, key, values),
    value => formatNumber(language, value),
    (value, long) => formatDate(language, value, long),
    (amount, currency) => formatMoney(language, amount, currency),
  );
}

test('Mini App Help exposes the closed topic list with complete localized pairs', () => {
  assert.ok(Object.isFrozen(helpTopics));
  assert.deepEqual(helpTopics, ['Sub', 'Device', 'Traffic', 'Network', 'Refunds', 'Privacy']);
  for (const language of Object.keys(languages)) {
    const keys = messageKeys(language);
    const pairs = helpTopics.flatMap(topic => ['faq' + topic, 'answer' + topic]);
    assert.deepEqual(keys.filter(key => /^(faq|answer)[A-Z]/.test(key)), pairs.toSorted(), language);
    assert.equal(new Set(helpTopics.map(topic => translate(language, 'faq' + topic))).size, helpTopics.length);
  }
});

test('Mini App Help copy is plain text without submission or contact destinations', () => {
  const keys = ['helpDescription', ...helpTopics.flatMap(topic => ['faq' + topic, 'answer' + topic])];
  for (const language of Object.keys(languages)) {
    for (const key of keys) {
      const message = translate(language, key);
      assert.ok(message.trim(), `${language}/${key}`);
      assert.doesNotMatch(message, /[<>{}]|(?:https?:\/\/|tg:\/\/|mailto:|tel:|www\.)/i, `${language}/${key}`);
    }
  }
});

test('marketing starts unset and accepts explicit choices in either direction', () => {
  const preference = createDemoNotificationPreference();
  assert.equal(preference.marketing, 'unset');
  for (const choice of ['opted_in', 'opted_in', 'opted_out', 'opted_out', 'opted_in']) {
    assert.equal(preference.choose(choice), true);
    assert.equal(preference.marketing, choice);
  }
});

test('invalid marketing actions preserve each existing choice', () => {
  const preference = createDemoNotificationPreference();
  for (const state of ['unset', 'opted_in', 'opted_out']) {
    if (state !== 'unset') preference.choose(state);
    for (const invalid of [undefined, null, false, true, 'unset', ' opt_in ', 'OPTED_IN', 'constructor', [], {}]) {
      assert.equal(preference.choose(invalid), false);
      assert.equal(preference.marketing, state);
    }
  }
});

test('a new demo notification preference resets independently of previous choices', () => {
  const first = createDemoNotificationPreference();
  const second = createDemoNotificationPreference();
  first.choose('opted_out');
  second.choose('opted_in');
  assert.equal(createDemoNotificationPreference().marketing, 'unset');
  assert.equal(first.marketing, 'opted_out');
  assert.equal(second.marketing, 'opted_in');
});

test('notification labels and distinct status messages are available in every locale', () => {
  const statusKeys = ['marketingUnset', 'marketingOptedIn', 'marketingOptedOut'];
  const keys = ['notifications', 'serviceNotices', 'serviceNoticesHint', 'marketingNotices', 'marketingHint',
    'marketingDemo', 'marketingEnable', 'marketingDisable', ...statusKeys];
  for (const lang of Object.keys(languages)) {
    for (const key of keys) {
      assert.ok(messageKeys(lang).includes(key), `${lang}/${key}`);
      assert.ok(translate(lang, key).trim(), `${lang}/${key}`);
    }
    assert.notEqual(translate(lang, 'marketingEnable'), translate(lang, 'marketingDisable'));
    assert.equal(new Set(statusKeys.map(key => translate(lang, key))).size, statusKeys.length);
  }
});

test('only closed resource outcomes are published, without contradictory payloads', async () => {
  for (const resource of ['subscription', 'traffic', 'devices', 'payments', 'quote']) {
    for (const state of ['empty', 'unknown', 'unavailable', 'error']) {
      assert.deepEqual(await valueFrom(resource, { state }), { state });
    }
    for (const incoming of [
      undefined, null, [], 123, { state: 'loading' }, { state: 'staleQuote' },
      { state: 'unknown', value: 0 }, { state: 'invalid & "' }, { state: 'ready' },
    ]) {
      assert.deepEqual(await valueFrom(resource, incoming), error);
    }
  }
  assert.deepEqual(await valueFrom('other', { state: 'empty' }), error);
});

test('rejected and synchronous failing adapters degrade to the same error', async () => {
  assert.deepEqual(await read('subscription', { read: async () => { throw new Error('fixture'); } }), error);
  assert.deepEqual(await read('subscription', { read() { throw new Error('fixture'); } }), error);
});

test('data fields are own readable values, with no coercion of types', async () => {
  let calls = 0;
  const accessor = { state: 'ready', get value() { calls++; return subscription; } };
  assert.deepEqual(await valueFrom('subscription', accessor), error);
  assert.equal(calls, 0);
  assert.deepEqual(await valueFrom('subscription', Object.create(ready(subscription))), error);
  assert.deepEqual(await valueFrom('traffic', ready({ ...traffic, limit: { valueOf() { calls++; return 120; } } })), error);
  assert.equal(calls, 0);
});

test('copied publication drops unknown fields and remains stable when source values change', async () => {
  const input = { ...devices, items: [{ ...device, privateNotes: 'fixture only' }] };
  const result = await valueFrom('devices', { ...ready(input), metadata: { unrelated: true } });
  input.items[0].kind = 'computer';
  input.items.length = 0;
  input.available = 0;
  assert.deepEqual(result, ready(devices));
});

test('subscription accepts the display lifecycle and explicit missing dates', async () => {
  for (const status of lifecycle) {
    const value = status === 'pending'
      ? { ...subscription, status, startedAt: null, until: null } : { ...subscription, status };
    assert.deepEqual(await valueFrom('subscription', ready(value)), ready(value));
  }
  const leapDay = { ...subscription, startedAt: '2024-02-29' };
  assert.deepEqual(await valueFrom('subscription', ready(leapDay)), ready(leapDay));
});

test('subscription rejects invalid lifecycle, oversized names and impossible or reversed dates', async () => {
  for (const patch of [
    { status: 'not-a-lifecycle' }, { status: ['active'] }, { name: '' }, { name: 'a'.repeat(81) },
    { name: 'left\u202eright' }, { startedAt: undefined }, { startedAt: '2026-02-29' },
    { startedAt: '2026-11-28T00:00:00Z' }, { until: '2026-11-27' }, { until: '2026-02-30' },
  ]) {
    assert.deepEqual(await valueFrom('subscription', ready({ ...subscription, ...patch })), error);
  }
});

test('traffic preserves zero and full usage, while missing and unknown stay absent', async () => {
  const zero = ready({ ...traffic, used: 0, remaining: 120 });
  const exhausted = ready({ ...traffic, used: 120, remaining: 0 });
  assert.deepEqual(await valueFrom('traffic', zero), zero);
  assert.deepEqual(await valueFrom('traffic', exhausted), exhausted);
  assert.deepEqual(await valueFrom('traffic', { state: 'unknown' }), { state: 'unknown' });
  assert.deepEqual(await valueFrom('traffic', ready({ ...traffic, used: undefined })), error);
  for (const lang of ['ru', 'en', 'ar']) {
    assert.match(records(lang).traffic(zero), /aria-valuenow="0"/);
    assert.match(records(lang).traffic(exhausted), /--fill:100%/);
    assert.doesNotMatch(records(lang).traffic(error), /role="meter"|NaN|Infinity/);
  }
});

test('traffic rejects unsafe meter values and inconsistent supplied quantities', async () => {
  for (const patch of [
    { used: NaN }, { used: -1 }, { used: '36.8' }, { used: 121 },
    { limit: 0 }, { limit: Infinity }, { limit: 1e10 },
    { remaining: 200 }, { remaining: 0 }, { remaining: null }, { sampledAt: '2026-11-31' },
  ]) {
    const result = await valueFrom('traffic', ready({ ...traffic, ...patch }));
    assert.deepEqual(result, error);
    assert.doesNotMatch(records('en').traffic(result), /role="meter"/);
  }
});

test('stale records retain date labels and keep historical device controls unavailable', async () => {
  for (const [resource, value, render] of [
    ['subscription', subscription, 'subscriptionDetail'],
    ['traffic', traffic, 'trafficDetail'],
    ['devices', devices, 'deviceSummary'],
    ['payments', [payment], 'paymentList'],
  ]) {
    const result = await valueFrom(resource, stale(value));
    assert.deepEqual(result, stale(value));
    for (const lang of ['ru', 'en', 'ar']) {
      const html = records(lang)[render](result);
      assert.match(html, /data-state="stale"/);
      assert.doesNotMatch(html, /data-action="(?:add|remove)"/);
    }
    assert.deepEqual(await valueFrom(resource, { state: 'stale', value }), error);
    assert.deepEqual(await valueFrom(resource, { ...stale(value), asOf: '2026-02-30' }), error);
  }
  assert.doesNotMatch(records('en').deviceList(stale(devices)), /data-action="remove"/);
  assert.deepEqual(await valueFrom('traffic', { ...stale(traffic), asOf: '2026-11-27' }), error);
});

test('devices honor consistent capacity and empty states without activating full or zero slots', async () => {
  const full = ready({ items: [device], capacity: 1, available: 0 });
  const zero = { state: 'empty', value: { items: [], capacity: 0, available: 0 } };
  const empty = { state: 'empty', value: { items: [], capacity: 2, available: 2 } };
  for (const value of [full, zero, empty]) assert.deepEqual(await valueFrom('devices', value), value);
  for (const value of [full, zero]) assert.match(records('en').addDevice(value), /disabled/);
  assert.doesNotMatch(records('en').addDevice(empty), /disabled/);
  assert.equal(records('en').addDevice(error), '');
  assert.doesNotMatch(records('en').deviceList(error), /data-action="remove"/);
});

test('devices reject excessive capacity, duplicate IDs and invalid kinds or dates', async () => {
  for (const patch of [
    { capacity: 11 }, { capacity: 1e9 }, { capacity: 1.5 }, { capacity: '2' }, { capacity: 0 },
    { available: 0 }, { available: Infinity }, { items: Array(3).fill(device) },
    { items: [device, device], available: 0 }, { items: [null] }, { items: Array(1) },
    ...[{ id: 0 }, { id: '1' }, { id: Number.MAX_SAFE_INTEGER + 1 }, { kind: 'constructor' },
      { kind: ['mobile'] }, { kind: 'router' }, { date: '2026-13-01' }].map(bad => ({ items: [{ ...device, ...bad }] })),
  ]) {
    assert.deepEqual(await valueFrom('devices', ready({ ...devices, ...patch })), error);
  }
  assert.deepEqual(await valueFrom('devices', { state: 'empty', value: devices }), error);
  assert.deepEqual(await valueFrom('devices', ready({ items: [], capacity: 2, available: 2 })), error);
});

test('payment records are bounded, unique and deliberately omit financial fields', async () => {
  const entries = Array.from({ length: 100 }, (_, i) => ({ ...payment, id: 'PAY-' + i }));
  assert.deepEqual(await valueFrom('payments', ready(entries)), ready(entries));
  for (const value of [
    [], [...entries, { ...payment, id: 'PAY-100' }], [payment, payment], [null],
    ...[{ id: 'p'.repeat(81) }, { id: ' ' }, { date: '2026-11-31' },
      { status: 'paymentOther' }].map(bad => [{ ...payment, ...bad }]),
  ]) {
    assert.deepEqual(await valueFrom('payments', ready(value)), error);
  }
  const withAmount = await valueFrom('payments', ready([{ ...payment, amount: 9, currency: 'USD' }]));
  assert.deepEqual(withAmount, ready([payment]));
  assert.match(records('en').paymentList(withAmount), /Amount unknown/);
});

test('safe strings with markup characters render as text in all three locales', async () => {
  const label = 'A & <B> "C"';
  const sub = await valueFrom('subscription', ready({ ...subscription, name: label }));
  const payments = await valueFrom('payments', ready([{ ...payment, id: label }]));
  for (const lang of ['ru', 'en', 'ar']) {
    for (const rendered of [records(lang).subscription(sub), records(lang).paymentList(payments)]) {
      assert.match(rendered, /A &amp; &lt;B&gt; &quot;C&quot;/);
      assert.doesNotMatch(rendered, /<B>/);
    }
  }
});

test('all 40 quote selections stay bound and unconfigured with the default source', async () => {
  const source = createFixtureSource({ delay: 0 });
  const selections = subscriptionTerms.flatMap(days => deviceOptions.map(devices => ({ days, devices })));
  assert.equal(selections.length, 40);
  await Promise.all(selections.map(async selection => {
    assert.deepEqual(await read('quote', source, { selection }), ready({ selection, price: null, trafficGb: null }));
  }));
});

test('quotes discard stale or mismatched values and reject invalid selections', async () => {
  assert.deepEqual(await valueFrom('quote', ready(quote), { selection: otherSelection }), { state: 'staleQuote' });
  assert.deepEqual(await valueFrom('quote', { state: 'stale', value: quote }), { state: 'staleQuote' });
  for (const invalid of [undefined, { days: 31, devices: 1 }, { days: 30, devices: 11 }, { days: '30', devices: 1 }]) {
    assert.deepEqual(await valueFrom('quote', ready({ ...quote, selection: invalid })), error);
    assert.deepEqual(await valueFrom('quote', ready(quote), { selection: invalid }), error);
  }
});

test('quotes preserve explicit zero, enforce sample-only price and reject unsupported currency', async () => {
  const price = { amount: 0, currency: 'USD' };
  const sample = ready({ ...quote, price, sample: true, trafficGb: 0 });
  const context = { selection, scenario: 'quoteSample' };
  const allowed = await valueFrom('quote', sample, context);
  assert.deepEqual(allowed, sample);
  assert.match(records('en').quoteSummary(allowed, selection), /data-quote-sample/);
  assert.doesNotMatch(records('en').quoteSummary(allowed, selection), /Not configured/);
  assert.deepEqual(await valueFrom('quote', sample), error);
  assert.deepEqual(await valueFrom('quote', ready({ ...quote, price }), context), error);
  assert.deepEqual(await valueFrom('quote', ready({ ...quote, trafficGb: 0 })), ready({ ...quote, trafficGb: 0 }));
  for (const invalid of [
    { amount: NaN, currency: 'USD' }, { amount: -1, currency: 'USD' },
    { amount: 1e10, currency: 'USD' }, { amount: 1, currency: 'not a currency' }, { amount: 1, currency: 'ZZZ' },
  ]) {
    assert.deepEqual(await valueFrom('quote', ready({ ...quote, price: invalid, sample: true }), context), error);
  }
  for (const trafficGb of [undefined, Infinity, -1, '0']) {
    assert.deepEqual(await valueFrom('quote', ready({ ...quote, trafficGb })), error);
  }
});

test('fixture reads preserve retry, sample quotes and local add/remove/promo behavior', async () => {
  const source = createFixtureSource({ delay: 0 });
  const options = { signal: new AbortController().signal };
  const sample = await read('quote', source, { selection, scenario: 'quoteSample' });
  assert.equal(sample.value.sample, true);
  assert.deepEqual(await read('traffic', source, { scenario: 'retry' }), error);
  assert.equal((await read('traffic', source, { scenario: 'retry', retry: true })).state, 'ready');
  const initial = await read('devices', source);
  assert.equal(await source.mutate('add', 'tablet', options), true);
  const updated = await read('devices', source);
  const added = updated.value.items.at(-1);
  assert.equal(added.kind, 'tablet');
  assert.equal(updated.value.available, initial.value.available - 1);
  assert.equal(await source.mutate('remove', added.id, options), true);
  assert.deepEqual(await read('devices', source), initial);
  assert.equal(await source.mutate('promo', 'DEMO50', options), 'promoSuccess');
  assert.equal((await read('traffic', source)).value.limit, 170);
});

test('current malformed results stay local to their resource and never trigger mutations', async () => {
  const visible = [];
  const reader = createResourceReader({
    read: resource => resource === 'devices' ? ready({ ...devices, capacity: 99 }) : ready(subscription),
    mutate() { assert.fail('Reads may not trigger fixture mutations'); },
  }, (key, result) => visible.push([key, result]));
  await reader.load(['devices', 'subscription'], {});
  assert.deepEqual(new Map(visible), new Map([['devices', error], ['subscription', ready(subscription)]]));
});

test('canceled or superseded malformed and rejected reads cannot overwrite the current view', async () => {
  const pending = [];
  const visible = [];
  const reader = createResourceReader({
    read(resource, { signal }) {
      return new Promise((resolve, reject) => pending.push({ signal, resolve, reject }));
    },
  }, (key, result) => visible.push([key, result]));
  const previous = reader.load(['traffic', 'devices'], {});
  await Promise.resolve();
  const current = reader.load(['traffic'], {});
  await Promise.resolve();
  assert.ok(pending[0].signal.aborted && pending[1].signal.aborted);
  pending[2].resolve(ready(traffic));
  await current;
  pending[0].resolve(ready({ ...traffic, limit: 0 }));
  pending[1].reject(new Error('late read rejection'));
  await previous;

  const canceled = reader.load(['devices'], {});
  await Promise.resolve();
  reader.cancel();
  pending[3].resolve(ready(devices));
  await canceled;
  assert.deepEqual(visible, [['traffic', ready(traffic)]]);
});

test('the quote is bound to a captured request selection even when the caller changes it', async () => {
  const selected = { ...selection };
  const source = {
    read(resource, options) {
      assert.deepEqual(options.selection, selection);
      assert.ok(Object.isFrozen(options.selection));
      return ready({ ...quote, selection: options.selection });
    },
  };
  const pending = read('quote', source, { selection: selected });
  Object.assign(selected, otherSelection);
  assert.deepEqual(await pending, ready(quote));
});
