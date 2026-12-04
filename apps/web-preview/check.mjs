import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createFixtureSource, deviceOptions, subscriptionTerms } from '../../design/preview/data.mjs';
import { copy } from './copy.mjs';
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
