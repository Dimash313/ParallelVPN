import assert from 'node:assert/strict';
import { test } from 'node:test';
import { translate } from '../../design/preview/locale.mjs';
import { keys, label } from './copy.mjs';
import { allowed, catalogFor, healthScenarios, newCampaign, newHealthPreview, newSession, rolePages,
  saveCampaign, saveCatalog, validateCampaign } from './model.mjs';
import { viewHealth, viewPromotions } from './views.mjs';

test('the notification preview retains a localized name on a group', () => {
  for (const language of ['ru', 'en', 'ar']) {
    const l = key => label(language, key);
    const html = viewPromotions({ l, t: (key, values) => translate(language, key, values), number: String,
      session: newSession(), draft: newCampaign() });
    assert.ok(html.includes(`<div class="notification-card" role="group" aria-label="${l('notification')}">`), language);
  }
});

test('all local strings and role pages have RU, EN and AR copy', () => {
  for (const language of ['ru', 'en', 'ar']) {
    for (const key of keys) assert.ok(label(language, key)?.trim(), `${language} ${key}`);
    for (const page of new Set(Object.values(rolePages).flat())) {
      assert.ok(label(language, page));
      if (page !== 'overview') assert.ok(label(language, page + 'Hint'));
    }
  }
});

test('synthetic capabilities deny unrelated surfaces and local writes', () => {
  assert.equal(allowed('unknown', 'overview'), false);
  assert.equal(allowed('admin', 'payments'), false);
  assert.equal(allowed('support', 'accounts'), false);
  assert.equal(allowed('support', 'payments'), false);
  assert.equal(allowed('billing', 'promotions'), false);
  assert.equal(allowed('reviewer', 'catalog'), false);
  assert.equal(allowed('reviewer', 'audit'), true);
  const session = newSession();
  const before = structuredClone(session);
  assert.deepEqual(saveCampaign(session, 'billing', newCampaign()), { errors: ['restricted'] });
  assert.equal(saveCatalog(session, 'support', { days: 30, devices: 1 },
    { price: 'inReview', allowance: 'unconfigured' }), false);
  assert.deepEqual(session, before);
});

test('campaign validation, create/update and session reset are deterministic', () => {
  const session = newSession();
  const draft = { ...newCampaign(), name: 'DEMO', discount: 20 };
  assert.deepEqual(validateCampaign(draft), []);
  assert.deepEqual(validateCampaign({ ...draft, discount: 8.5 }), ['invalidDiscount']);
  assert.deepEqual(validateCampaign({ ...draft, scope: 'term', scopeValue: '31' }), ['invalidScope']);
  assert.deepEqual(validateCampaign({ ...draft, scope: 'slots', scopeValue: '0' }), ['invalidScope']);
  assert.deepEqual(validateCampaign({ ...draft, scope: 'code', scopeValue: 'bad!' }), ['invalidScope']);
  assert.deepEqual(validateCampaign({ ...draft, state: 'scheduled' }), ['invalidDates']);
  assert.deepEqual(validateCampaign({ ...draft, start: '2026-02-30', end: '2026-03-01' }), ['invalidDates']);
  assert.deepEqual(validateCampaign({ ...draft, message: 'x'.repeat(281) }), ['invalidDetails']);
  const saved = saveCampaign(session, 'admin', draft);
  assert.equal(saved.campaign.id, 'DEMO-PROMO-002');
  const changed = saveCampaign(session, 'admin', { ...saved.campaign, state: 'paused' });
  assert.equal(changed.campaign.state, 'paused');
  assert.equal(session.campaigns.length, 2);
  assert.equal(session.audit[0].event, 'eventCampaign');
  assert.equal(newSession().campaigns.length, 1);
});

test('catalog flags apply only to the selected combination and never contain numbers', () => {
  const session = newSession();
  const chosen = { days: 360, devices: 10 };
  assert.equal(saveCatalog(session, 'admin', chosen, { price: 50, allowance: 10 }), false);
  assert.equal(saveCatalog(session, 'admin', { days: 360, devices: 11 },
    { price: 'inReview', allowance: 'inReview' }), false);
  assert.equal(saveCatalog(session, 'admin', chosen, { price: 'inReview', allowance: 'unconfigured' }), true);
  assert.equal(catalogFor(session, chosen).price, 'inReview');
  assert.equal(catalogFor(session, { days: 360, devices: 1 }).price, 'unconfigured');
});

test('health scenarios and component states use closed fixture values', () => {
  assert.deepEqual(healthScenarios, ['normal', 'degraded', 'unavailable', 'stale', 'unknown', 'recovery']);
  assert.ok(Object.isFrozen(healthScenarios));
  const preview = newHealthPreview();
  const examples = healthScenarios.map(scenario => {
    assert.equal(preview.select(scenario), true);
    assert.equal(preview.scenario, scenario);
    assert.ok(Object.isFrozen(preview.observation));
    assert.deepEqual(Object.keys(preview.observation).sort(), ['freshness', 'lastState', 'observedAt', 'state']);
    return [preview.observation.state, preview.observation.freshness];
  });
  assert.deepEqual(examples, [
    ['available', 'current'], ['degraded', 'current'], ['unavailable', 'current'],
    ['unknown', 'stale'], ['unknown', 'unknown'], ['recovered', 'current'],
  ]);
});

test('invalid health choices retain the selected example and observation', () => {
  const preview = newHealthPreview();
  preview.select('degraded');
  const previous = preview.observation;
  for (const value of ['', 'DEGRADED', 'unknown ', 'toString', '__proto__', {}, 1, null, undefined]) {
    assert.equal(preview.select(value), false);
    assert.equal(preview.scenario, 'degraded');
    assert.equal(preview.observation, previous);
  }
});

test('a stale health observation carries historical evidence while missing evidence has no time', () => {
  const preview = newHealthPreview();
  preview.select('stale');
  assert.deepEqual(preview.observation, {
    state: 'unknown', freshness: 'stale', observedAt: '2026-12-01T09:30:00Z', lastState: 'available',
  });
  preview.select('unknown');
  assert.deepEqual(preview.observation, {
    state: 'unknown', freshness: 'unknown', observedAt: null, lastState: null,
  });
});

test('recovery selects a fixed synthetic snapshot independent of the previous example', () => {
  const preview = newHealthPreview();
  preview.select('recovery');
  const recovery = preview.observation;
  assert.deepEqual(recovery, {
    state: 'recovered', freshness: 'current', observedAt: '2026-12-01T10:15:00Z', lastState: null,
  });
  preview.select('unavailable');
  assert.equal(preview.observation.observedAt, '2026-12-01T10:13:00Z');
  preview.select('recovery');
  assert.equal(preview.observation, recovery);
});

test('health reset and a new document restore the normal example independently', () => {
  const preview = newHealthPreview();
  const normal = preview.observation;
  preview.select('unavailable');
  const another = newHealthPreview();
  assert.equal(another.scenario, 'normal');
  assert.equal(another.observation, normal);
  another.select('stale');
  preview.reset();
  assert.equal(preview.scenario, 'normal');
  assert.equal(preview.observation, normal);
  assert.equal(another.scenario, 'stale');
});

test('health is an aggregate read-only view with unchanged role and business state', () => {
  const pages = {
    admin: ['overview', 'accounts', 'catalog', 'promotions', 'audit', 'health'],
    support: ['overview', 'support', 'health'],
    billing: ['overview', 'payments', 'health'],
    reviewer: ['overview', 'audit', 'health'],
  };
  const session = newSession();
  saveCampaign(session, 'admin', { ...newCampaign(), name: 'DEMO' });
  saveCatalog(session, 'admin', { days: 30, devices: 1 }, { price: 'inReview', allowance: 'unconfigured' });
  const before = structuredClone(session);
  const health = newHealthPreview();
  const l = key => label('en', key);
  for (const scenario of healthScenarios) {
    health.select(scenario);
    const view = viewHealth({ l, language: 'en', health });
    for (const role of Object.keys(pages)) {
      assert.equal(allowed(role, 'health'), true);
      assert.equal(viewHealth({ l, language: 'en', health, role, session }), view);
    }
    assert.match(view, /data-health-provider="unknown">Unknown</);
    assert.match(view, /Rendered in this browser/);
    assert.doesNotMatch(view, /DEMO-|<form\b|<button\b|\bhref=|data-resource=/);
  }
  assert.equal(allowed('unknown', 'health'), false);
  assert.deepEqual(rolePages, pages);
  assert.deepEqual(session, before);
});
