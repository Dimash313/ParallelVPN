import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createFixtureSource, deviceOptions, subscriptionTerms } from '../../design/preview/data.mjs';
import { copy } from './copy.mjs';

test('site copy has the same nonempty keys in all three languages', () => {
  const keys = Object.keys(copy.en).sort();
  for (const messages of Object.values(copy)) {
    assert.deepEqual(Object.keys(messages).sort(), keys);
    assert.ok(Object.values(messages).every(message => message.trim()));
  }
});

test('every public subscription combination stays unconfigured', async () => {
  const source = createFixtureSource({ delay: 0 });
  const signal = new AbortController().signal;
  const selections = subscriptionTerms.flatMap(days => deviceOptions.map(devices => ({ days, devices })));
  assert.equal(selections.length, 40);
  await Promise.all(selections.map(async selection => {
    const result = await source.read('quote', { selection, signal });
    assert.deepEqual(result, { state: 'ready', value: { selection, price: null, trafficGb: null } });
  }));
});

test('cabinet supports both unknown data and an explicitly stale snapshot', async () => {
  const source = createFixtureSource({ delay: 0 });
  const signal = new AbortController().signal;
  for (const resource of ['subscription', 'traffic', 'devices']) {
    assert.deepEqual(await source.read(resource, { scenario: 'unknown', signal }), { state: 'unknown' });
    const stale = await source.read(resource, { scenario: 'stale', signal });
    assert.equal(stale.state, 'stale');
    assert.ok(stale.asOf && stale.value);
  }
});
