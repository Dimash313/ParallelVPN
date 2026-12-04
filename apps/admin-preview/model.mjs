import { demo } from '../../design/preview/demo.mjs';
import { deviceOptions, subscriptionTerms, validSelection } from '../../design/preview/data.mjs';

export { deviceOptions, subscriptionTerms };

export const rolePages = Object.freeze({
  admin: Object.freeze(['overview', 'accounts', 'catalog', 'promotions', 'audit', 'health']),
  support: Object.freeze(['overview', 'support', 'health']),
  billing: Object.freeze(['overview', 'payments', 'health']),
  reviewer: Object.freeze(['overview', 'audit', 'health']),
});

export const scenarios = ['default', 'unknown', 'stale'];
export const scopes = ['global', 'term', 'slots', 'category', 'code'];
export const categories = ['newAccounts', 'returningAccounts'];
export const campaignStates = ['draft', 'scheduled', 'paused'];
export const unsetStates = ['unconfigured', 'inReview'];
export const cases = Object.freeze([
  Object.freeze({ id: 'DEMO-CASE-014', account: demo.account, subject: 'caseUsage', status: 'caseOpen' }),
  Object.freeze({ id: 'DEMO-CASE-018', account: demo.account, subject: 'caseCancellation', status: 'caseEscalated' }),
]);

const healthExamples = Object.freeze({
  normal: Object.freeze({
    state: 'available', freshness: 'current', observedAt: '2026-12-01T10:14:00Z', lastState: null,
  }),
  degraded: Object.freeze({
    state: 'degraded', freshness: 'current', observedAt: '2026-12-01T10:12:00Z', lastState: null,
  }),
  unavailable: Object.freeze({
    state: 'unavailable', freshness: 'current', observedAt: '2026-12-01T10:13:00Z', lastState: null,
  }),
  stale: Object.freeze({
    state: 'unknown', freshness: 'stale', observedAt: '2026-12-01T09:30:00Z', lastState: 'available',
  }),
  unknown: Object.freeze({
    state: 'unknown', freshness: 'unknown', observedAt: null, lastState: null,
  }),
  recovery: Object.freeze({
    state: 'recovered', freshness: 'current', observedAt: '2026-12-01T10:15:00Z', lastState: null,
  }),
});
export const healthScenarios = Object.freeze(Object.keys(healthExamples));

export function newHealthPreview() {
  let scenario = 'normal';
  return Object.freeze({
    get scenario() { return scenario; },
    get observation() { return healthExamples[scenario]; },
    select(choice) {
      if (!healthScenarios.includes(choice)) return false;
      scenario = choice;
      return true;
    },
    reset() { scenario = 'normal'; },
  });
}

const initial = Object.freeze({
  id: 'DEMO-PROMO-001', name: '', discount: 15, scope: 'global', scopeValue: '',
  start: '2026-12-08', end: '2026-12-18', state: 'draft', audience: 'all', channel: 'cabinet',
  subject: '', message: '',
});
const readAudit = { event: 'eventFixture', id: 'DEMO-AUDIT-001', at: '2026-12-01T10:12:00Z' };

export function allowed(role, page) {
  return Object.hasOwn(rolePages, role) && rolePages[role].includes(page);
}

export function newCampaign() {
  return { ...initial, id: null, start: '', end: '' };
}

export function newSession() {
  return { campaigns: [{ ...initial }], catalog: {}, audit: [{ ...readAudit }], nextCampaign: 2 };
}

function validDate(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(value);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

function validScope(scope, value) {
  if (scope === 'global') return value === '';
  if (scope === 'term') return subscriptionTerms.some(term => String(term) === value);
  if (scope === 'slots') return deviceOptions.some(slots => String(slots) === value);
  if (scope === 'category') return categories.includes(value);
  return scope === 'code' && /^[A-Z0-9-]{3,24}$/.test(value);
}

export function validateCampaign(draft) {
  const errors = [];
  if (draft.name.length > 60) errors.push('invalidName');
  if (!Number.isInteger(draft.discount) || draft.discount < 1 || draft.discount > 100) errors.push('invalidDiscount');
  if (!validScope(draft.scope, draft.scopeValue)) errors.push('invalidScope');
  if ((draft.start || draft.end || draft.state === 'scheduled')
      && (!validDate(draft.start) || !validDate(draft.end) || draft.start >= draft.end)) errors.push('invalidDates');
  if (!campaignStates.includes(draft.state)
      || !['all', 'eligible'].includes(draft.audience)
      || !['cabinet', 'telegram'].includes(draft.channel)
      || draft.subject.length > 80 || draft.message.length > 280) errors.push('invalidDetails');
  return errors;
}

function audit(session, event, id) {
  session.audit.unshift({ event, id, at: null });
}

export function saveCampaign(session, role, draft) {
  if (!allowed(role, 'promotions')) return { errors: ['restricted'] };
  const errors = validateCampaign(draft);
  if (errors.length) return { errors };
  const index = session.campaigns.findIndex(campaign => campaign.id === draft.id);
  if (draft.id !== null && index < 0) return { errors: ['invalidDetails'] };
  const id = draft.id ?? 'DEMO-PROMO-' + String(session.nextCampaign++).padStart(3, '0');
  const campaign = { ...draft, id };
  if (index < 0) session.campaigns.push(campaign);
  else session.campaigns[index] = campaign;
  audit(session, 'eventCampaign', id);
  return { campaign };
}

export function saveCatalog(session, role, selection, terms) {
  if (!allowed(role, 'catalog') || !validSelection(selection)
      || !unsetStates.includes(terms.price) || !unsetStates.includes(terms.allowance)) return false;
  const key = `${selection.days}/${selection.devices}`;
  session.catalog[key] = { price: terms.price, allowance: terms.allowance };
  audit(session, 'eventCatalog', key);
  return true;
}

export function catalogFor(session, selection) {
  return session.catalog[`${selection.days}/${selection.devices}`]
    || { price: 'unconfigured', allowance: 'unconfigured' };
}
