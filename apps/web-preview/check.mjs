import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createFixtureSource, deviceOptions, subscriptionTerms } from '../../design/preview/data.mjs';
import { createDemoNotificationPreference } from '../../design/preview/demo.mjs';
import { languages, messageKeys, translate } from '../../design/preview/locale.mjs';
import { copy, supportTopics } from './copy.mjs';
import { startWebPreview } from './serve.mjs';

async function previewOrigin(t) {
  const server = await startWebPreview({ port: 0 });
  t.after(() => server[Symbol.asyncDispose]());
  return `http://127.0.0.1:${server.address().port}`;
}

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

test('connection and cabinet aliases redirect GET and HEAD to their local canonical routes', async t => {
  const origin = await previewOrigin(t);
  for (const route of ['/connect', '/cabinet']) {
    for (const method of ['GET', 'HEAD']) {
      const response = await fetch(`${origin}${route}`, { method, redirect: 'manual' });
      assert.equal(response.status, 308, `${method} ${route}`);
      assert.equal(response.headers.get('location'), `${route}/`);
      assert.equal(await response.text(), '');
    }
  }
});

test('connection, public site and cabinet serve the shared shell with the same restrictive headers', async t => {
  const origin = await previewOrigin(t);
  const shell = await (await fetch(`${origin}/`)).text();
  assert.match(shell, /<script type="module" src="\/apps\/web-preview\/app\.mjs"><\/script>/);

  for (const route of ['/', '/cabinet/', '/connect/']) {
    for (const method of ['GET', 'HEAD']) {
      const response = await fetch(`${origin}${route}`, { method });
      assert.equal(response.status, 200, `${method} ${route}`);
      assert.equal(response.headers.get('content-type'), 'text/html; charset=utf-8');
      assert.equal(response.headers.get('content-length'), String(Buffer.byteLength(shell)));
      assert.equal(response.headers.get('x-content-type-options'), 'nosniff');
      assert.equal(response.headers.get('content-security-policy'),
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; worker-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'");
      assert.equal(await response.text(), method === 'HEAD' ? '' : shell);
    }
  }
});

test('preview exposes only read methods, explicit routes and allowlisted local assets', async t => {
  const origin = await previewOrigin(t);
  const asset = await fetch(`${origin}/apps/web-preview/app.mjs`);
  assert.equal(asset.status, 200);
  assert.equal(asset.headers.get('content-type'), 'text/javascript; charset=utf-8');
  await asset.text();

  const rejected = [
    ['POST', '/'],
    ['POST', '/cabinet'],
    ['POST', '/cabinet/'],
    ['POST', '/connect'],
    ['POST', '/connect/'],
    ['OPTIONS', '/connect/'],
    ['POST', '/apps/web-preview/app.mjs'],
    ['GET', '/missing/'],
    ['GET', '/connect/missing/'],
    ['HEAD', '/connect/missing/'],
    ['GET', '/apps/web-preview/index.html'],
    ['GET', '/apps/web-preview/check.mjs'],
  ];
  for (const [method, route] of rejected) {
    const response = await fetch(`${origin}${route}`, { method, redirect: 'manual' });
    assert.equal(response.status, 404, `${method} ${route}`);
    assert.equal(response.headers.get('location'), null);
    assert.equal(await response.text(), '');
  }
});

test('cabinet marketing uses the shared closed preference states', () => {
  const preference = createDemoNotificationPreference();
  assert.equal(preference.marketing, 'unset');
  for (const state of ['unset', 'opted_in', 'opted_out', 'opted_in']) {
    if (state !== 'unset') assert.equal(preference.choose(state), true);
    for (const action of [undefined, null, true, 'unset', 'OPTED_IN', 'constructor', {}]) {
      assert.equal(preference.choose(action), false);
      assert.equal(preference.marketing, state);
    }
  }
});

test('a fresh cabinet notification preference starts unset and is isolated', () => {
  const first = createDemoNotificationPreference();
  const second = createDemoNotificationPreference();
  first.choose('opted_out');
  second.choose('opted_in');
  assert.equal(first.marketing, 'opted_out');
  assert.equal(second.marketing, 'opted_in');
  assert.equal(createDemoNotificationPreference().marketing, 'unset');
});

test('cabinet notification choices and distinct statuses use shared localized copy', () => {
  const status = ['marketingUnset', 'marketingOptedIn', 'marketingOptedOut'];
  const keys = ['notifications', 'serviceNotices', 'serviceNoticesHint', 'marketingNotices', 'marketingHint',
    'marketingDemo', 'marketingEnable', 'marketingDisable', ...status];
  for (const language of Object.keys(languages)) {
    const available = new Set(messageKeys(language));
    for (const key of keys) {
      assert.ok(available.has(key) && translate(language, key).trim(), `${language}/${key}`);
    }
    assert.notEqual(translate(language, 'marketingEnable'), translate(language, 'marketingDisable'));
    assert.equal(new Set(status.map(key => translate(language, key))).size, status.length);
  }
});

test('cabinet notifications use the existing document and local assets', async t => {
  const origin = await previewOrigin(t);
  const cabinet = await fetch(origin + '/cabinet/#settings');
  assert.equal(cabinet.status, 200);
  assert.equal(cabinet.headers.get('set-cookie'), null);
  await cabinet.text();
  for (const asset of ['demo.mjs', 'locale.mjs']) {
    const response = await fetch(`${origin}/design/preview/${asset}`, { method: 'HEAD' });
    assert.equal(response.status, 200);
    assert.equal(response.headers.get('content-type'), 'text/javascript; charset=utf-8');
  }
  const response = await fetch(origin + '/cabinet/notifications/');
  assert.equal(response.status, 404);
  await response.text();
});

test('web support has only the six ordered topics', () => {
  assert.deepEqual(supportTopics, ['Plans', 'Access', 'Data', 'Traffic', 'Refunds', 'PrivacyRequests']);
  assert.ok(Object.isFrozen(supportTopics));
});

test('every support topic has a distinct question and plain-text answer in RU, EN and AR', () => {
  const keys = supportTopics.flatMap(topic => [`question${topic}`, `answer${topic}`]);
  for (const language of Object.keys(languages)) {
    const messages = copy[language];
    assert.deepEqual(Object.keys(messages).filter(key => /^(question|answer)/.test(key)).sort(), [...keys].sort());
    assert.equal(new Set(keys.map(key => messages[key])).size, keys.length);
    for (const key of ['supportText', ...keys]) {
      const message = messages[key];
      assert.ok(typeof message === 'string' && message.trim().length > 0, `${language}/${key}`);
      assert.doesNotMatch(message, /[<>&]|(?:https?:|mailto:|tel:)|\b(?:www\.|[^\s@]+@[^\s@]+\.)/iu, `${language}/${key}`);
    }
  }
});

test('web support stays in the read-only site and cabinet documents', async t => {
  const origin = await previewOrigin(t);
  for (const route of ['/', '/cabinet/']) {
    const response = await fetch(`${origin}${route}#support`);
    assert.equal(response.status, 200);
    assert.equal(response.headers.get('set-cookie'), null);
    assert.match(response.headers.get('content-security-policy'), /connect-src 'none';.*form-action 'none'/);
    await response.text();
    for (const path of ['support/', 'refunds/', 'privacy-requests/']) {
      for (const method of ['GET', 'POST']) {
        const rejected = await fetch(`${origin}${route}${path}`, { method, redirect: 'manual' });
        assert.equal(rejected.status, 404, `${method} ${route}${path}`);
        assert.equal(await rejected.text(), '');
      }
    }
  }
});
