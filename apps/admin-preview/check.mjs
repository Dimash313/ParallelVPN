import assert from 'node:assert/strict';
import { test } from 'node:test';
import { keys, label } from './copy.mjs';
import { allowed, catalogFor, newCampaign, newSession, rolePages,
  saveCampaign, saveCatalog, validateCampaign } from './model.mjs';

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
